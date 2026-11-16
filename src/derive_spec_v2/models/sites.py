"""Models for the decision-site inventory (D17–D19).

A site is a place in mined legacy code where behavior is decided: a branch, a
raise, a route, or (only where the project declares a pattern) a write. The
inventory is deterministic; dispositions are recorded against selectors so a
person can dismiss a whole plumbing file at once.
"""

from __future__ import annotations

import json
from pathlib import Path

from filelock import FileLock
from pydantic import BaseModel, Field, ValidationError

from derive_spec_v2.models.disposition import UnreadableStoreError
from derive_spec_v2.state import STATE_DIRNAME
from derive_spec_v2.textio import write_text_atomic

ANALYSIS_SUBDIR = "analysis"
SITES_FILENAME = "sites.json"
SITE_DISPOSITIONS_FILENAME = "site-dispositions.json"
SITE_KINDS = ("branch", "raise", "route", "write")
FINDERS = ("ast", "tree-sitter", "pattern", "config")
NOT_A_RULE = "not-a-rule"
OPEN = "open"
SITE_DISPOSITIONS = (NOT_A_RULE, OPEN)
SITE_CLASSES = ("cited", NOT_A_RULE, OPEN)


class Site(BaseModel):
    id: str  # <file>:<line>:<kind>, with #n for a repeat on the same line
    file: str
    line: int
    kind: str
    finder: str  # ast | tree-sitter | pattern | config
    text: str = ""  # the source line, one line, at most 160 characters (untrusted: never in a prompt)


class ParserRecord(BaseModel):
    """Which finder a language's files used in one build, and the grammar behind it."""

    finder: str  # ast | tree-sitter | pattern
    package: str | None = None
    version: str | None = None

    def describe(self) -> str:
        grammar = f" ({self.package} {self.version})" if self.package else ""
        return f"{self.finder}{grammar}"


class SitesFile(BaseModel):
    """``analysis/sites.json``."""

    runId: str = ""
    at: str = ""
    files: int = 0  # mined files a finder read
    uninventoried: list[str] = Field(default_factory=list)  # mined files no finder can read
    byFinder: dict[str, int] = Field(default_factory=dict)
    parsers: dict[str, ParserRecord] | None = None  # per language; None in a file from before D7
    sites: list[Site] = Field(default_factory=list)


class SiteDisposition(BaseModel):
    selector: str  # a site id, a file, or file:first-last
    disposition: str  # not-a-rule | open (open withdraws)
    note: str = ""
    at: str = ""


class SiteDispositionsFile(BaseModel):
    entries: list[SiteDisposition] = Field(default_factory=list)


def sites_path(output_dir: Path) -> Path:
    return output_dir / ANALYSIS_SUBDIR / SITES_FILENAME


def site_dispositions_path(output_dir: Path) -> Path:
    return output_dir / STATE_DIRNAME / SITE_DISPOSITIONS_FILENAME


def load_sites(output_dir: Path) -> SitesFile | None:
    """The run's inventory, or None when it was never built. A file that exists but
    is not an inventory raises ``UnreadableStoreError`` (never read as "no sites")."""
    path = sites_path(output_dir)
    if not path.exists():
        return None
    try:
        return SitesFile.model_validate(json.loads(path.read_text(encoding="utf-8", errors="replace")))
    except (OSError, ValueError, ValidationError) as exc:
        raise UnreadableStoreError.reading(path, exc, store="sites") from exc


def load_site_dispositions(output_dir: Path) -> SiteDispositionsFile:
    path = site_dispositions_path(output_dir)
    if not path.exists():
        return SiteDispositionsFile()
    try:
        return SiteDispositionsFile.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise UnreadableStoreError.reading(path, exc, store="site dispositions") from exc


def latest_site_dispositions(store: SiteDispositionsFile) -> dict[str, SiteDisposition]:
    """Newest record per selector, in the order the selectors were first recorded."""
    latest: dict[str, SiteDisposition] = {}
    for entry in store.entries:
        latest[entry.selector] = entry
    return latest


def append_site_disposition(output_dir: Path, entry: SiteDisposition) -> None:
    """Append under the workspace lock; raises ``UnreadableStoreError`` (writing nothing)
    over a store it cannot read."""
    path = site_dispositions_path(output_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(path) + ".lock"):
        store = load_site_dispositions(output_dir)
        store.entries.append(entry)
        write_text_atomic(path, store.model_dump_json(indent=1))
