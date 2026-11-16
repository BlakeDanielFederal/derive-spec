"""Which grammars a run's languages would use, and installing the missing ones (D5, D8).

``ds2 sites parsers`` reads only: the languages among the files the run mined, the
finder each would get, and whether its grammar is installed and loads.
``ds2 sites parsers install`` adds, into the interpreter ds2 runs in, the pinned
package of each on-demand language the run mined whose grammar is not installed —
nothing else, never ``--upgrade``, never a removal, and ``--no-deps`` so no other
package moves.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections import Counter
from pathlib import PurePosixPath
from typing import Any

from derive_spec_v2.findings import Finding, warning
from derive_spec_v2.sites import SitesContext, mined_files
from derive_spec_v2.sites import grammars as registry
from derive_spec_v2.sites.finders import language_of
from derive_spec_v2.sites.grammars import BY_LANGUAGE, MISSING, ON_DEMAND, Unavailable, grammar_of

INSTALL_TIMEOUT_SECONDS = 600
_TAIL_LINES = 4


def _languages(ctx: SitesContext) -> tuple[Counter[str], Counter[str]]:
    """(files per language with some finder or mapping, files per suffix with none)."""
    known: Counter[str] = Counter()
    unknown: Counter[str] = Counter()
    for rel in mined_files(ctx):
        if rel.lower().endswith(".py"):
            known["python"] += 1
        elif (grammar := grammar_of(rel)) is not None:
            known[grammar.language] += 1
        elif (patterns := language_of(rel)) is not None:
            known[patterns.name] += 1
        else:
            unknown[PurePosixPath(rel).suffix.lower() or "(no suffix)"] += 1
    return known, unknown


def _row(language: str, files: int) -> dict[str, Any]:
    row: dict[str, Any] = {"language": language, "files": files}
    grammar = BY_LANGUAGE.get(language)
    if language == "python":
        return {**row, "finder": "ast", "source": None, "installed": None, "loadable": None, "package": None}
    if grammar is None:
        return {
            **row,
            "finder": "pattern",
            "source": None,
            "installed": None,
            "loadable": None,
            "package": None,
        }
    loaded = registry.load(language)
    usable = not isinstance(loaded, Unavailable)
    installed = registry.version(grammar) is not None
    fallback = "pattern" if any(suffix in _PATTERN_SUFFIXES for suffix in grammar.suffixes) else None
    return {
        **row,
        "finder": "tree-sitter" if usable else fallback,
        "source": grammar.source,
        "installed": installed,
        "loadable": usable,
        "package": grammar.package,
        "version": registry.version(grammar),
        "pin": grammar.pin,
        "detail": None if usable else loaded.detail,
    }


_PATTERN_SUFFIXES = frozenset(
    suffix for grammar in BY_LANGUAGE.values() for suffix in grammar.suffixes if language_of(f"x{suffix}")
)


def parsers_report(ctx: SitesContext) -> tuple[dict[str, Any], list[Finding]]:
    known, unknown = _languages(ctx)
    rows = [_row(language, files) for language, files in sorted(known.items())]
    payload = {
        "interpreter": sys.executable,
        "languages": rows,
        "noParser": [{"suffix": suffix, "files": files} for suffix, files in sorted(unknown.items())],
    }
    return payload, _report_findings(rows)


def _missing(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [row for row in rows if row.get("source") == ON_DEMAND and not row["installed"]]


def _report_findings(rows: list[dict[str, Any]]) -> list[Finding]:
    findings: list[Finding] = []
    if missing := _missing(rows):
        findings.append(
            warning(
                "W_SITES_PARSER_MISSING",
                "mined files are in a language ds2 can parse but whose grammar is not installed "
                "(`ds2 sites parsers install <run>` adds it)",
                element=", ".join(
                    f"{row['language']} ({row['files']} file(s), {row['package']}=={row['pin']})"
                    for row in missing
                ),
            )
        )
    unusable = [row for row in rows if row.get("installed") and row.get("loadable") is False]
    if unusable:
        findings.append(
            warning(
                "W_SITES_PARSER_UNUSABLE",
                "a grammar is installed but will not load; its language's files fall back",
                element="; ".join(f"{row['language']}: {row['detail']}" for row in unusable),
            )
        )
    return findings


def installer_argv(requirement: str) -> list[str]:
    """``uv pip install`` into this interpreter when uv is on PATH, else this
    interpreter's pip. ``--no-deps``: a grammar wheel needs nothing, and nothing else
    may move."""
    uv = shutil.which("uv")
    if uv:
        return [uv, "pip", "install", "--python", sys.executable, "--no-deps", requirement]
    return [sys.executable, "-m", "pip", "install", "--no-deps", requirement]


def run_installer(argv: list[str]) -> tuple[int, str]:
    try:
        done = subprocess.run(  # noqa: S603 - argv is built above from a pinned table
            argv, capture_output=True, text=True, timeout=INSTALL_TIMEOUT_SECONDS, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, f"{type(exc).__name__}: {exc}"
    return done.returncode, (done.stderr or "") + (done.stdout or "")


def install_parsers(ctx: SitesContext) -> tuple[dict[str, Any], list[Finding]]:
    known, _unknown = _languages(ctx)
    wanted = [
        BY_LANGUAGE[language]
        for language in sorted(known)
        if language in BY_LANGUAGE
        and BY_LANGUAGE[language].source == ON_DEMAND
        and registry.version(BY_LANGUAGE[language]) is None
    ]
    installed: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    for grammar in wanted:
        requirement = f"{grammar.package}=={grammar.pin}"
        argv = installer_argv(requirement)
        code, output = run_installer(argv)
        tail = " | ".join(line.strip() for line in output.strip().splitlines()[-_TAIL_LINES:] if line.strip())
        entry = {"language": grammar.language, "package": grammar.package, "version": grammar.pin}
        if code != 0:
            failed.append({**entry, "reason": "install", "message": tail})
            continue
        registry.forget()
        loaded = registry.load(grammar.language)
        if isinstance(loaded, Unavailable):
            reason = "install" if loaded.reason == MISSING else "load"
            failed.append({**entry, "reason": reason, "message": loaded.detail})
        else:
            installed.append(entry)
    payload = {"interpreter": sys.executable, "installed": installed, "failed": failed}
    return payload, _install_findings(failed)


def _install_findings(failed: list[dict[str, Any]]) -> list[Finding]:
    findings: list[Finding] = []
    not_installed = [row for row in failed if row["reason"] == "install"]
    if not_installed:
        findings.append(
            warning(
                "W_SITES_PARSER_INSTALL_FAILED",
                "a grammar package could not be installed into this interpreter (it needs `uv` on PATH or "
                "pip in the environment, and the package index); its language's files fall back",
                element="; ".join(
                    f"{row['language']} ({row['package']}=={row['version']}): {row['message']}"
                    for row in not_installed
                ),
                where=sys.executable,
            )
        )
    unloadable = [row for row in failed if row["reason"] == "load"]
    if unloadable:
        findings.append(
            warning(
                "W_SITES_PARSER_UNUSABLE",
                "a grammar was installed but will not load; its language's files fall back",
                element="; ".join(f"{row['language']}: {row['message']}" for row in unloadable),
            )
        )
    return findings
