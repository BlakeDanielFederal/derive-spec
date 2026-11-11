"""The decision-site inventory (D17–D19): what the mined legacy code decides, and
whether extraction accounted for it.

``ds2 sites build`` lists every branch, raise, route and project-declared write
in the files a run mined — deterministically, with zero runner calls, and
outside every prompt. Each site is ``cited`` by a confirmed rule, dismissed
(``not-a-rule``) by a recorded selector, or ``open``.
"""

from __future__ import annotations

import fnmatch
import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from derive_spec_v2.config import Config
from derive_spec_v2.findings import Finding, error, warning
from derive_spec_v2.models.disposition import UnreadableStoreError
from derive_spec_v2.models.rules import RuleCatalog
from derive_spec_v2.models.sites import (
    NOT_A_RULE,
    OPEN,
    SITE_DISPOSITIONS,
    SITE_KINDS,
    Site,
    SiteDisposition,
    SiteDispositionsFile,
    SitesFile,
    append_site_disposition,
    load_site_dispositions,
    load_sites,
    sites_path,
)
from derive_spec_v2.models.state import RunStateDoc
from derive_spec_v2.reconcile import citation_ranges
from derive_spec_v2.sites.finders import (
    ConfigPattern,
    Found,
    config_sites,
    language_of,
    pattern_sites,
    python_sites,
)
from derive_spec_v2.state import STATE_DIRNAME, STATE_FILENAME
from derive_spec_v2.textio import one_line, write_text_atomic

ANALYSIS_SUBDIR = "analysis"
RULES_RESULT_FILENAME = "rules_result.json"
MODULES_FILENAME = "extract-rules.modules.json"
TEXT_LIMIT = 160
LISTED_OPEN = 50
_SELECTOR_RANGE = re.compile(r"^(?P<file>.+):(?P<first>\d+)-(?P<last>\d+)$")


@dataclass
class SitesContext:
    output_dir: Path
    state: RunStateDoc
    catalog: RuleCatalog

    @property
    def legacy_root(self) -> Path:
        return Path(self.state.source)


def load_sites_run(output_dir: Path) -> tuple[SitesContext | None, list[Finding]]:
    from derive_spec_v2.group import partial_finding

    try:
        state = RunStateDoc.model_validate_json(
            (output_dir / STATE_DIRNAME / STATE_FILENAME).read_text(encoding="utf-8")
        )
        catalog = RuleCatalog.model_validate_json(
            (output_dir / ANALYSIS_SUBDIR / RULES_RESULT_FILENAME).read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as exc:
        return None, [
            error("E_CONFIG", f"the inventory needs a run with a catalog: {exc}", where=str(output_dir))
        ]
    if (partial := partial_finding(catalog, output_dir)) is not None:
        return None, [partial]
    return SitesContext(output_dir=output_dir, state=state, catalog=catalog), []


def mined_files(ctx: SitesContext) -> list[str]:
    """The files the run mined: its shard list, plus the catalog's mined list (a lens
    run has no shard list). Repo-relative posix paths, sorted."""
    files: set[str] = set()
    try:
        shards = json.loads((ctx.output_dir / ANALYSIS_SUBDIR / MODULES_FILENAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        shards = []
    for shard in shards if isinstance(shards, list) else []:
        if isinstance(shard, dict):
            files.update(str(rel) for rel in shard.get("files", []))
    if ctx.catalog.progress is not None:
        files.update(ctx.catalog.progress.minedFiles)
    return sorted(Path(rel).as_posix() for rel in files)


def _found_in(rel: str, text: str, patterns: list[ConfigPattern]) -> tuple[list[tuple[int, str, str]], bool]:
    """(line, kind, finder) for one file, and whether any finder can read it."""
    own: Found | None = None
    finder = "pattern"
    language = language_of(rel)
    if rel.lower().endswith(".py"):
        own = python_sites(text)
        finder = "ast" if own is not None else "pattern"
    if own is None and language is not None:
        own = pattern_sites(text, language)
    declared = config_sites(rel, text, patterns)
    covered = own is not None or any(pattern.covers(rel) for pattern in patterns)
    found = [(line, kind, finder) for line, kind in own or []]
    seen = {(line, kind) for line, kind, _ in found}
    found += [(line, kind, "config") for line, kind in declared if (line, kind) not in seen]
    return found, covered


def build_sites(ctx: SitesContext, cfg: Config) -> tuple[SitesFile | None, list[Finding]]:
    """List every decision site in the mined files and write ``analysis/sites.json``.
    Refuses (writing nothing) a legacy tree that is no longer the one the run read:
    line numbers must be the ones citations use."""
    from derive_spec_v2.extract.pipeline import snapshot_source

    root = ctx.legacy_root
    recorded = ctx.state.sourceSnapshot
    if not root.is_dir():
        return None, [error("E_SITES_SOURCE_CHANGED", f"the legacy tree {root} is gone", where=str(root))]
    current = snapshot_source(root)
    # the path-and-size fingerprint misses a same-size edit; a recorded git commit catches it
    moved = bool(recorded.commit) and (current.commit != recorded.commit or current.dirty != recorded.dirty)
    fingerprinted = bool(recorded.manifestSha or recorded.legacyManifestSha)
    if moved or (fingerprinted and not recorded.same_source(current)):
        return None, [
            error(
                "E_SITES_SOURCE_CHANGED",
                f"{root} is no longer the tree this run read (its fingerprint differs from the one "
                "recorded at run start); the inventory's line numbers would not be the citations'",
                where=str(root),
            )
        ]
    patterns = [
        ConfigPattern(entry.kind, entry.glob, re.compile(entry.regex)) for entry in cfg.sites.patterns
    ]
    sites: list[Site] = []
    uninventoried: list[str] = []
    read = 0
    for rel in mined_files(ctx):
        try:
            text = (root / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            uninventoried.append(rel)
            continue
        found, covered = _found_in(rel, text, patterns)
        if not covered:
            uninventoried.append(rel)
            continue
        read += 1
        lines = text.splitlines()
        repeats: dict[tuple[int, str], int] = {}
        order = {kind: index for index, kind in enumerate(SITE_KINDS)}
        for line, kind, finder in sorted(found, key=lambda item: (item[0], order[item[1]])):
            repeats[(line, kind)] = seen = repeats.get((line, kind), 0) + 1
            suffix = f"#{seen}" if seen > 1 else ""
            source_line = lines[line - 1] if 0 < line <= len(lines) else ""
            sites.append(
                Site(
                    id=f"{rel}:{line}:{kind}{suffix}",
                    file=rel,
                    line=line,
                    kind=kind,
                    finder=finder,
                    text=one_line(source_line.strip(), TEXT_LIMIT),
                )
            )
    by_finder: dict[str, int] = {}
    for site in sites:
        by_finder[site.finder] = by_finder.get(site.finder, 0) + 1
    inventory = SitesFile(
        runId=ctx.state.runId,
        at=datetime.now(UTC).isoformat(timespec="seconds"),
        files=read,
        uninventoried=uninventoried,
        byFinder=dict(sorted(by_finder.items())),
        sites=sites,
    )
    write_text_atomic(sites_path(ctx.output_dir), inventory.model_dump_json(indent=1) + "\n")
    return inventory, _uninventoried_findings(inventory)


def _uninventoried_findings(inventory: SitesFile) -> list[Finding]:
    if not inventory.uninventoried:
        return []
    return [
        warning(
            "W_SITES_UNINVENTORIED",
            f"{len(inventory.uninventoried)} mined file(s) have no site finder (add `sites.patterns` "
            "for them); their decisions are not in the inventory",
            element=", ".join(inventory.uninventoried[:8]),
        )
    ]


# ---------------------------------------------------------------------------
# classification


def selector_covers(selector: str, site: Site) -> bool:
    """A selector is a site id, a file path, or ``file:first-last``."""
    if selector in (site.id, site.file):
        return True
    ranged = _SELECTOR_RANGE.match(selector)
    return bool(
        ranged
        and Path(ranged["file"]).as_posix() == site.file
        and int(ranged["first"]) <= site.line <= int(ranged["last"])
    )


@dataclass
class Classified:
    site: Site
    klass: str  # cited | not-a-rule | open
    rules: list[str] = field(default_factory=list)  # the confirmed rules citing the line
    note: str = ""


def cited_lines(catalog: RuleCatalog, root: Path | None) -> dict[str, list[tuple[int, int, str]]]:
    """file -> (start, end, rule id) for every confirmed rule's citation and other
    sightings. Rejected and pending candidates cite nothing."""
    ranges: dict[str, list[tuple[int, int, str]]] = {}
    for rule in catalog.confirmed:
        for citation in [rule.source, *rule.alsoCited]:
            for path, start, end in citation_ranges(citation, root):
                ranges.setdefault(path, []).append((start, end, rule.ruleId or rule.name))
    return ranges


def classify(
    sites: list[Site],
    cited: dict[str, list[tuple[int, int, str]]],
    dispositions: SiteDispositionsFile,
) -> tuple[list[Classified], list[str]]:
    """Each site's class, and the dismissing selectors that cover no site (stale).
    The newest record PER SELECTOR wins (``open`` withdraws that selector); a site is
    dismissed while any selector whose newest record is ``not-a-rule`` covers it."""
    latest: dict[str, SiteDisposition] = {}
    for entry in dispositions.entries:
        latest[entry.selector] = entry
    dismissing = [entry for entry in latest.values() if entry.disposition == NOT_A_RULE]
    covered: set[str] = set()
    classified: list[Classified] = []
    for site in sites:
        rules = sorted({rule for start, end, rule in cited.get(site.file, []) if start <= site.line <= end})
        covering = [entry for entry in dismissing if selector_covers(entry.selector, site)]
        covered.update(entry.selector for entry in covering)
        if rules:
            classified.append(Classified(site, "cited", rules))
        elif covering:
            classified.append(Classified(site, NOT_A_RULE, note=covering[-1].note))
        else:
            classified.append(Classified(site, OPEN))
    stale = [sel for sel, entry in latest.items() if entry.disposition == NOT_A_RULE and sel not in covered]
    return classified, stale


def classified_sites(ctx: SitesContext) -> tuple[SitesFile, list[Classified], list[str]] | None:
    """The run's inventory with every site classed, or None when it was never built.
    Raises ``UnreadableStoreError`` for an inventory or dispositions file it cannot read."""
    inventory = load_sites(ctx.output_dir)
    if inventory is None:
        return None
    classified, stale = classify(
        inventory.sites, cited_lines(ctx.catalog, ctx.legacy_root), load_site_dispositions(ctx.output_dir)
    )
    return inventory, classified, stale


def totals(classified: list[Classified]) -> dict[str, Any]:
    by_kind = {
        kind: {
            klass: sum(1 for item in classified if item.site.kind == kind and item.klass == klass)
            for klass in ("cited", NOT_A_RULE, OPEN)
        }
        for kind in SITE_KINDS
        if any(item.site.kind == kind for item in classified)
    }
    return {
        "sites": len(classified),
        "cited": sum(1 for item in classified if item.klass == "cited"),
        NOT_A_RULE: sum(1 for item in classified if item.klass == NOT_A_RULE),
        OPEN: sum(1 for item in classified if item.klass == OPEN),
        "byKind": by_kind,
    }


def open_by_file(classified: list[Classified]) -> list[dict[str, Any]]:
    """Files with open sites, most open first (then by path)."""
    counts: dict[str, list[int]] = {}
    for item in classified:
        entry = counts.setdefault(item.site.file, [0, 0])
        entry[1] += 1
        entry[0] += item.klass == OPEN
    rows = [{"file": name, "open": found, "sites": total} for name, (found, total) in counts.items() if found]
    return sorted(rows, key=lambda row: (-row["open"], row["file"]))


def sites_summary(ctx: SitesContext) -> dict[str, Any] | None:
    """The totals the report, `ds2 status` and the tracker show; None with no inventory."""
    found = classified_sites(ctx)
    if found is None:
        return None
    inventory, classified, _stale = found
    return {
        **totals(classified),
        "uninventoried": len(inventory.uninventoried),
        "byFinder": inventory.byFinder,
        "files": open_by_file(classified),
        "builtAt": inventory.at,
    }


def sites_status(
    ctx: SitesContext, *, file_glob: str | None = None, show_all: bool = False
) -> tuple[dict[str, Any] | None, list[Finding]]:
    """What extraction has not accounted for: totals, per-file open counts, the open sites."""
    try:
        found = classified_sites(ctx)
    except UnreadableStoreError as exc:
        return None, [exc.finding]
    if found is None:
        return None, [
            error(
                "E_CONFIG",
                f"no site inventory in {ctx.output_dir}; run `ds2 sites build {ctx.output_dir}` first",
                where=str(sites_path(ctx.output_dir)),
            )
        ]
    inventory, classified, stale = found
    if file_glob:
        classified = [
            item
            for item in classified
            if fnmatch.fnmatch(item.site.file, file_glob)
            or fnmatch.fnmatch(Path(item.site.file).name, file_glob)
        ]
    still_open = [item for item in classified if item.klass == OPEN]
    listed = still_open if show_all else still_open[:LISTED_OPEN]
    payload = {
        **totals(classified),
        "uninventoried": inventory.uninventoried,
        "byFinder": inventory.byFinder,
        "files": open_by_file(classified),
        "openSites": [
            {"id": item.site.id, "kind": item.site.kind, "finder": item.site.finder, "text": item.site.text}
            for item in listed
        ],
        "openListed": len(listed),
        "builtAt": inventory.at,
    }
    findings: list[Finding] = []
    if still_open:
        findings.append(
            warning(
                "W_SITES_OPEN",
                f"{len(still_open)} decision site(s) are neither cited by a confirmed rule nor marked "
                "not-a-rule",
                element=", ".join(row["file"] for row in payload["files"][:8]),
            )
        )
    findings.extend(
        warning(
            "W_SITES_STALE_SELECTOR", "this not-a-rule selector covers no site of the inventory", element=sel
        )
        for sel in stale
    )
    findings.extend(_uninventoried_findings(inventory))
    return payload, findings


def set_site_disposition(
    ctx: SitesContext, selector: str, disposition: str, note: str | None
) -> tuple[dict[str, Any] | None, list[Finding]]:
    """Record that the sites a selector covers are not rules (or withdraw that)."""
    if disposition not in SITE_DISPOSITIONS:
        return None, [
            error(
                "E_SITES_VOCAB",
                f"'{disposition}' is not a site disposition ({', '.join(SITE_DISPOSITIONS)})",
                element=selector,
            )
        ]
    note = one_line(note or "", 500).strip()
    if disposition == NOT_A_RULE and not note:
        return None, [
            error(
                "E_SITES_VOCAB",
                "not-a-rule needs --note saying why these sites are not rules",
                element=selector,
            )
        ]
    try:
        inventory = load_sites(ctx.output_dir)
        load_site_dispositions(ctx.output_dir)  # refuse an unreadable store before writing
    except UnreadableStoreError as exc:
        return None, [exc.finding]
    if inventory is None:
        return None, [
            error(
                "E_CONFIG",
                f"no site inventory in {ctx.output_dir}; run `ds2 sites build {ctx.output_dir}` first",
            )
        ]
    selector = selector.strip()
    covers = sum(1 for site in inventory.sites if selector_covers(selector, site))
    append_site_disposition(
        ctx.output_dir,
        SiteDisposition(
            selector=selector,
            disposition=disposition,
            note=note,
            at=datetime.now(UTC).isoformat(timespec="seconds"),
        ),
    )
    findings = []
    if not covers:
        findings.append(
            warning(
                "W_SITES_STALE_SELECTOR",
                "recorded, but the selector covers no site of the inventory",
                element=selector,
            )
        )
    return {"selector": selector, "disposition": disposition, "covers": covers}, findings


__all__ = [
    "Classified",
    "SitesContext",
    "build_sites",
    "classified_sites",
    "classify",
    "cited_lines",
    "load_sites_run",
    "mined_files",
    "open_by_file",
    "selector_covers",
    "set_site_disposition",
    "sites_status",
    "sites_summary",
    "totals",
]
