"""The reset's table list (add-database-reset-and-act-checks D2, D3): one read-only,
journaled call in `ds2 acts draft`, and the mechanical checks on its names."""

from __future__ import annotations

import re
from pathlib import Path

from derive_spec_v2.config import Config
from derive_spec_v2.findings import Finding, warning
from derive_spec_v2.models.reset import ENGINE, DroppedTable, ResetFile, ResetTables
from derive_spec_v2.models.rules import RuleCatalog
from derive_spec_v2.prompts import render, untrusted_block
from derive_spec_v2.runner.base import RunnerCall
from derive_spec_v2.textio import fence, one_line

TEMPLATE = "draft_reset"
_PART = r"[A-Za-z_][A-Za-z0-9_]{0,62}"
TABLE_NAME = re.compile(rf"^(?:{_PART}\.)?{_PART}$")


def reset_call(catalog: RuleCatalog, source: Path, cfg: Config) -> RunnerCall:
    names = [obj.name for obj in catalog.dataObjects]
    listed = "\n".join(
        f"- {one_line(obj.name, 120)} ({one_line(obj.source, 200)})" for obj in catalog.dataObjects
    )
    prompt = render(
        "draft_reset.md",
        untrusted=untrusted_block(),
        source=str(source),
        engine=ENGINE,
        objects=fence("CATALOG", listed) if listed else "- (none recorded)",
    )
    return RunnerCall(
        template=TEMPLATE,
        prompt=prompt,
        inputs={"dataObjects": names, "engine": ENGINE},
        cwd=source,
        schema_model=ResetTables,
        read_only=True,
        label="acts:reset",
        phase="acts",
        timeout_s=cfg.runner.timeout_s,
    )


def check_tables(names: list[str], root: Path, mined: list[str]) -> tuple[list[str], list[DroppedTable]]:
    """Keep a name when it is a plain identifier (one optional schema prefix) and its
    table part occurs as a whole word in a mined file (D3). Duplicates collapse."""
    texts: list[str] = []
    for rel in mined:
        try:
            texts.append((root / rel).read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    kept: list[str] = []
    dropped: list[DroppedTable] = []
    for raw in names:
        name = raw.strip()
        if name in kept:
            continue
        if not TABLE_NAME.match(name):
            dropped.append(DroppedTable(name=one_line(raw, 80), reason="not a plain table name"))
            continue
        word = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(name.rsplit('.', 1)[-1])}(?![A-Za-z0-9_])")
        if not any(word.search(text) for text in texts):
            dropped.append(DroppedTable(name=name, reason="found in no mined file"))
            continue
        kept.append(name)
    return kept, dropped


def settle_reset(
    reply: ResetTables | None, run_id: str, root: Path, mined: list[str]
) -> tuple[ResetFile | None, list[Finding]]:
    """The file to store and its findings; None when the call gave no valid reply."""
    if reply is None:
        return None, [
            warning("W_RESET_MISSING", "the reset call returned no valid reply; align.py is not generated")
        ]
    kept, dropped = check_tables(reply.tables, root, mined)
    findings = [
        warning("W_RESET_TABLE_DROPPED", f"dropped from the reset: {item.reason}", element=item.name)
        for item in dropped
    ]
    if not kept:
        findings.append(
            warning("W_RESET_MISSING", "no drafted table survived the checks; align.py is not generated")
        )
    return ResetFile(runId=run_id, tables=kept, dropped=dropped), findings
