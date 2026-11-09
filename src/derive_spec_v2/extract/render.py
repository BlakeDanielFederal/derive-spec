"""Render Stage A's catalog into BUSINESS_RULES.md and DATA_OBJECTS.md.

Ported from Anthropic's code-modernization plugin ``scripts/render_rules.py``
(Apache-2.0 — see NOTICE). The contract that downstream stages and the pane
rely on: rule cards are ``### RULE-NNN: <name>`` headings, numbered in document
order (category, then priority, then source), and every untrusted value is
one-line-sanitized where it is a heading or a table cell.
"""

from __future__ import annotations

import re
from pathlib import Path

from derive_spec_v2.models.rules import CATEGORIES, CITATION_RANGE_RE, RuleCatalog
from derive_spec_v2.textio import block, one_line, write_text_atomic

BUSINESS_RULES_FILENAME = "BUSINESS_RULES.md"
DATA_OBJECTS_FILENAME = "DATA_OBJECTS.md"

RULE_HEADING_RE = re.compile(r"^### RULE-\d{3}: ", re.MULTILINE)


def split_citation(value: object) -> tuple[str, str]:
    """One citation per rule: the first path:line[-line] is it; whatever follows
    (a second file, a note) comes back separately so later tools can rely on
    the citation alone."""
    text = " ".join(str(value if value is not None else "").split())
    # the citation reader shared with the rule validator and reconcile
    match = CITATION_RANGE_RE.match(text, 1 if text.startswith("`") else 0)
    if not match:
        return one_line(text, 200), ""
    primary = f"{match.group('path')}:{match.group('start')}" + (
        f"-{match.group('end')}" if match.group("end") else ""
    )
    rest = re.sub(r"\s*;\s*also\s+", "; ", text[match.end() :], flags=re.I)  # consolidated citations
    rest = re.sub(r"^[\s;,.\-–—`]*(?:also\s+)?", "", rest, flags=re.I)
    return one_line(primary, 200), one_line(rest.strip(" \t;,.-–—`"), 300)


def render_rule_card(number: int, rule) -> str:  # noqa: ANN001 - RuleCard
    rid = f"RULE-{number:03d}"
    source, _also = split_citation(rule.source)
    lines = [
        f"### {rid}: {one_line(rule.name, 120)}",
        f"**Category:** {one_line(rule.category, 20)}",
        f"**Priority:** {one_line(rule.priority, 4)}",
        f"**Source:** `{source.replace(chr(39), '')}`",
    ]
    extras: list[str] = []
    for extra in rule.alsoCited:
        cited, _ = split_citation(extra)
        if cited and cited != source and cited not in extras:
            extras.append(cited)
    if extras:
        lines.append("**Also cited:** " + "; ".join(extras))
    if getattr(rule, "anchor", ""):
        lines.append(f"**Anchor:** {block(rule.anchor)}")
    lines += [
        f"**Plain English:** {one_line(rule.plainEnglish, 400)}",
        "**Specification:**",
        f"  Given {block(rule.given)}",
        f"  When  {block(rule.when)}",
        f"  Then  {block(rule.then)}",
    ]
    if getattr(rule, "and_", None):
        lines.append(f"  And   {block(rule.and_)}")
    if rule.parameters:
        lines.append(f"**Parameters:** {block(rule.parameters)}")
    if rule.edgeCases:
        lines.append("**Edge cases handled:** " + "; ".join(one_line(case, 200) for case in rule.edgeCases))
    if rule.suspectedDefect:
        lines.append(f"**Suspected defect:** {block(rule.suspectedDefect)}")
    confidence = one_line(rule.confidence, 10)
    question = rule.smeQuestion
    suffix = f" — {one_line(question, 400)}" if question and confidence != "High" else ""
    lines.append(f"**Confidence:** {confidence}{suffix}")
    return "\n".join(lines)


def render_business_rules(catalog: RuleCatalog) -> str:
    """BUSINESS_RULES.md — the RULE-NNN contract document."""
    rules = sorted(catalog.confirmed, key=lambda r: (int(r.ruleId[5:]) if r.ruleId else 0, r.name))
    numbered = list(enumerate(rules, start=1))
    p0 = sum(1 for r in rules if r.priority == "P0")
    rejected = len(catalog.rejected)

    doc = [
        f"# Business Rules — {one_line(catalog.system, 80)}",
        "",
        f"At extraction: {len(rules)} confirmed rules ({p0} P0); later stages may add or "
        f"correct rules below. Each citation was checked by a second agent that read the "
        f"cited lines; {rejected} candidate rules were refuted and left out.",
        "",
        "| ID | Name | Category | Priority | Source | Confidence |",
        "|---|---|---|---|---|---|",
    ]
    for number, rule in numbered:
        source, _ = split_citation(rule.source)
        doc.append(
            f"| RULE-{number:03d} | {one_line(rule.name, 80)} | {one_line(rule.category, 20)} | "
            f"{one_line(rule.priority, 4)} | `{source[:80].replace(chr(39), '')}` | "
            f"{one_line(rule.confidence, 10)} |"
        )
    doc.append("")
    for category in CATEGORIES:
        group = [item for item in numbered if item[1].category == category]
        if not group:
            continue
        doc += [f"## {category}", ""]
        for number, rule in group:
            doc += [render_rule_card(number, rule), ""]

    sme = [(n, r) for n, r in numbered if r.confidence != "High"]
    doc += ["## Rules requiring SME confirmation", ""]
    if sme:
        for number, rule in sme:
            question = rule.smeQuestion or "Confirm this rule with someone who knows the system."
            doc.append(
                f"- **RULE-{number:03d}** ({one_line(rule.confidence, 10)}): {one_line(question, 400)}"
            )
    else:
        doc.append("None: every confirmed rule has High confidence.")
    doc.append("")

    if catalog.injectionFlags:
        doc += [
            "## ⚠ Instruction-shaped content found in source",
            "",
            "These lines of the source tried to steer automated analysis. A person should look at them.",
            "",
        ]
        doc += [f"- {one_line(flag, 300)}" for flag in catalog.injectionFlags]
        doc.append("")

    if catalog.folded:
        doc += [
            "## Rules folded into another",
            "",
            "These rules described the same behavior as another rule in a different place, "
            "so they were merged into it (the kept rule lists their locations under the "
            "citation):",
            "",
        ]
        doc += [
            f"- {one_line(f.name, 100)} ({one_line(f.source, 100)}) into {one_line(f.into, 100)}"
            for f in catalog.folded[:100]
        ]
        if len(catalog.folded) > 100:
            doc.append(f"- … and {len(catalog.folded) - 100} more")
        doc.append("")

    gaps = [
        ("never attempted (token budget or agent cap)", catalog.coverage.skippedModules),
        ("extractor returned nothing", catalog.coverage.failedModules),
        ("phases cut short", catalog.coverage.skippedPhases),
        (
            "candidate rules no referee judged",
            [
                f"{one_line(u.rule.get('name', ''), 80)} ({one_line(u.rule.get('source', ''), 80)})"
                for u in catalog.unverified
            ],
        ),
        ("P0 rules the panel did not judge", catalog.coverage.p0Unjudged),
    ]
    gaps = [(label, items) for label, items in gaps if items]
    if gaps:
        doc += ["## Coverage gaps", "", "These parts were NOT fully mined:", ""]
        for label, items in gaps:
            shown = ", ".join(one_line(item, 100) for item in items[:30])
            more = " …" if len(items) > 30 else ""
            doc.append(f"- **{len(items)} {label}:** {shown}{more}")
        if catalog.coverage.rerunModules:
            doc.append(
                f"\nA follow-up run for the {len(catalog.coverage.rerunModules)} affected "
                "shard(s) covers them."
            )
        doc.append("")

    return "\n".join(doc)


def render_data_objects(catalog: RuleCatalog) -> str:
    """DATA_OBJECTS.md — per-object field tables with consumer rule names."""
    objects = catalog.dataObjects
    doc = [f"# Data Objects — {one_line(catalog.system, 80)}", ""]
    if not objects:
        doc.append("No data objects were cataloged.")
    for obj in objects:
        doc += [
            f"## {one_line(obj.name, 100)}",
            f"Source: `{one_line(obj.source, 160).replace(chr(39), '')}`",
            "",
            "| Field | Type | Note |",
            "|---|---|---|",
        ]
        for field in obj.fields:
            doc.append(
                f"| {one_line(field.name, 80)} | {one_line(field.type, 60)} | {one_line(field.note, 160)} |"
            )
        if obj.consumedBy:
            doc += ["", "Used by: " + ", ".join(one_line(name, 80) for name in obj.consumedBy)]
        doc.append("")
    return "\n".join(doc)


def write_rendered(catalog: RuleCatalog, analysis_dir: Path) -> tuple[Path, Path]:
    """Write both documents atomically; returns (business_rules, data_objects)."""
    business = analysis_dir / BUSINESS_RULES_FILENAME
    objects = analysis_dir / DATA_OBJECTS_FILENAME
    write_text_atomic(business, render_business_rules(catalog))
    write_text_atomic(objects, render_data_objects(catalog))
    return business, objects
