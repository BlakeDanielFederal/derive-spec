"""Proposal packages: turn a feature package's verified statements into an OpenSpec change that a product
manager can read and a developer can build.

Statements render as a requirements list, but the rest of an OpenSpec change — why it matters, how the
requirements group, what is deliberately out of scope, which decisions a human owes, the design notes and
an ordered, verifiable task list — is synthesis. The host agent writes that synthesis as a **proposal plan**
(``schemas/proposal-plan.schema.json``). This module:

- :func:`facts` computes what the plan must rest on (live statements with their gaps, judge and quality
  labels, tables touched, legacy entry points, the target package layout);
- :func:`verify_plan` / :func:`submit_plan` check it mechanically — every live statement in exactly one
  theme, every gap-bearing statement addressed, no code identifiers or tool talk in product-facing text;
- :func:`render_package` writes ``proposal.md``, ``design.md``, ``tasks.md`` and orders the spec delta by
  theme, following OpenSpec's artifact instructions and the target repo's ``openspec/config.yaml`` rules;
- :func:`check` is the rubric: a package passes only when both readers are served.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from derive_spec import schemas
from derive_spec.findings import Finding, error, warn
from derive_spec.index import Index
from derive_spec.store import Ledger, basis_of, load_doc, panel_of, priority_of, referee_of, rule_card_of
from derive_spec.workspace import Workspace, atomic_write_json, read_json

LIVE = ("verified", "judged", "accepted")
MAX_WHAT_CHANGES = 12
MAX_PROPOSAL_WORDS = 1100  # ~2 pages
MAX_IMPL_DETAIL_SHARE = 0.10
TOOL_TALK = re.compile(
    r"\b(statements?|drafted|derive-spec|bundle|verifier|machine-verified|extracted|extraction|ledger)\b",
    re.I,
)
VERIFY_CMD = "mvn clean test"


# ---------------------------------------------------------------- facts


def plan_path(ws: Workspace, module: str, fp: str) -> Path:
    return ws.state / "proposals" / module / f"{fp}.json"


def load_plan(ws: Workspace, module: str, fp: str) -> dict[str, Any] | None:
    return read_json(plan_path(ws, module, fp), None)


def live_statements(ws: Workspace, module: str, fp: str) -> list[dict[str, Any]]:
    """Live statements in id order, each with ``prior_gaps`` and ``suspected_defects`` from its ledger history
    attached, plus its ``priority`` value and ``rule_card`` for the renderers (never written back)."""
    from derive_spec.config import judge_counts_for

    judge_counts = judge_counts_for(ws.root)
    ledger = Ledger.load(ws)
    out = []
    for st in sorted(load_doc(ws, module, fp)["statements"], key=lambda s: s["id"]):
        entry = ledger.entries.get(st["id"]) or {}
        if entry.get("status") in LIVE:
            out.append(
                {
                    **st,
                    "prior_gaps": _prior_gaps(entry, st),
                    "suspected_defects": _suspected_defects(entry),
                    "folded_gaps": _folded_gaps(entry),
                    "priority": priority_of(entry, judge_counts)["value"],
                    "rule_card": rule_card_of(entry),
                }
            )
    return out


def _short(symbol_id: str) -> str:
    return symbol_id.rsplit(":", 1)[-1].rsplit(".", 1)[-1]


def _tables(index: Index, statement: dict[str, Any], by_src: dict[str, list]) -> list[str]:
    found: set[str] = set()
    for ev in statement["evidence"]:
        symbols = index.resolve(ev["file"], ev["symbol"]) or [
            s for s in [index.innermost(ev["file"], ev["start_line"], ev["end_line"])] if s
        ]
        for sym in symbols:
            for edge in by_src.get(sym.id, []):
                if edge.kind in ("touches_table", "invokes_procedure"):
                    found.add(_short(edge.dst))
    return sorted(found)


def _prior_gaps(entry: dict[str, Any], statement: dict[str, Any]) -> list[str]:
    """Gaps an earlier version of the statement carried that the current one no longer does — revisions
    may resolve a question, but the plan must say so rather than lose it."""
    current = set(statement.get("gaps", []))
    seen: list[str] = []
    for version in entry.get("versions", []):
        for gap in version.get("gaps", []):
            if gap not in current and gap not in seen:
                seen.append(gap)
    return seen


def _folded_gaps(entry: dict[str, Any]) -> list[str]:
    """Gaps and suspected defects of the statements folded into this one: the plan must still answer them."""
    out: list[str] = []
    for item in entry.get("folded", []):
        out += [g for g in item.get("gaps", []) if g not in out]
        defect = item.get("suspected_defect")
        if defect and defect not in out:
            out.append(defect)
    return out


def _suspected_defects(entry: dict[str, Any]) -> list[str]:
    """The statement's current suspected defect plus any an earlier version carried that differs from it —
    a revision may drop a defect, but the plan must still answer it (like ``prior_gaps``)."""
    found: list[str] = []
    for card in [rule_card_of(entry)] + [v.get("rule_card") or {} for v in entry.get("versions", [])]:
        defect = card.get("suspected_defect")
        if defect and defect not in found:
            found.append(defect)
    return found


def _target_layout(target_root: Path | None, module: str, fp: str) -> dict[str, Any] | None:
    if target_root is None:
        return None
    main = target_root / "src" / "main" / "java"
    if not main.is_dir():
        return None
    package_dir = next(
        (d for d in sorted(main.rglob(fp)) if d.is_dir() and d.parent.name == module.replace("-", "")), None
    )
    if package_dir is None:
        return None
    rel = package_dir.relative_to(target_root).as_posix()
    files: dict[str, list[str]] = defaultdict(list)
    for java in sorted(package_dir.rglob("*.java")):
        sub = java.parent.relative_to(package_dir).as_posix()
        files[sub if sub != "." else "(root)"].append(java.stem)
    test_dir = target_root / "src" / "test" / "java" / package_dir.relative_to(main)
    tests = (
        sorted(p.relative_to(target_root).as_posix() for p in test_dir.rglob("*.java"))
        if test_dir.is_dir()
        else []
    )
    # The fp package is not the whole story: the module's other packages (tsca-api keeps a module's REST
    # controllers in `gateways`, its published interface in `api`) are where the change may actually land.
    # Without them the plan can claim a controller is missing while one already exists in `gateways`.
    siblings = {}
    for sub in sorted(package_dir.parent.iterdir()):
        if not sub.is_dir() or sub == package_dir:
            continue
        classes = sorted(p.stem for p in sub.rglob("*.java"))
        if classes:
            siblings[sub.name] = classes
    return {"package_dir": rel, "files": dict(files), "tests": tests, "module_packages": siblings}


def facts(
    ws: Workspace, index: Index, module: str, fp: str, target_root: Path | None = None
) -> dict[str, Any]:
    """Everything a proposal plan must rest on, computed — never written by the agent."""
    from derive_spec.assign import load as load_assign
    from derive_spec.config import judge_counts_for
    from derive_spec.store import _arch_purpose

    judge_counts = judge_counts_for(ws.root)
    ledger = Ledger.load(ws)
    by_src: dict[str, list] = defaultdict(list)
    for edge in index.edges:
        by_src[edge.src].append(edge)
    statements = []
    for st in live_statements(ws, module, fp):
        entry = ledger.entries.get(st["id"], {})
        statements.append(
            {
                "id": st["id"],
                "title": st["title"],
                "kind": st["kind"],
                "requirement": st["requirement"],
                "scenarios": [sc["name"] for sc in st["scenarios"]],
                "gaps": st.get("gaps", []),
                "prior_gaps": _prior_gaps(entry, st),
                "quality": (entry.get("quality") or {}).get("label"),
                "verdict": (entry.get("judge") or {}).get("verdict"),
                "review": (entry.get("review") or {}).get("status"),
                "handoff": (entry.get("handoff") or {}).get("verdict"),
                "basis": basis_of(entry),
                "priority": priority_of(entry, judge_counts),
                "rule_card": rule_card_of(entry),
                "suspected_defects": _suspected_defects(entry),
                "referee": referee_of(entry, st),
                "p0_panel": panel_of(entry, st),
                "folded": entry.get("folded", []),
                "folded_gaps": _folded_gaps(entry),
                "tables": _tables(index, st, by_src),
            }
        )
    dropped = []
    for sid, entry in sorted(ledger.entries.items()):
        in_package = (entry.get("module"), entry.get("feature_package")) == (module, fp)
        if "id" in entry and in_package and entry.get("status") in ("retired", "rejected"):
            why = next((h.get("why") for h in reversed(entry.get("history", [])) if h.get("why")), "")
            dropped.append(
                {"id": sid, "status": entry["status"], "title": entry.get("summary"), "reason": why}
            )
    entries = []
    for ep_id, owner in sorted(load_assign(ws).items()):
        if (owner.get("module"), owner.get("feature_package")) != (module, fp):
            continue
        ep = next((e for e in index.entrypoints if e.id == ep_id), None)
        if ep is not None:
            entries.append(
                {
                    "id": ep.id,
                    "kind": ep.kind,
                    "paths": ep.attrs.get("paths", []),
                    "methods": ep.attrs.get("methods", []),
                    "roles": ep.attrs.get("roles", []),
                }
            )
    tables = sorted({t for s in statements for t in s["tables"]})
    return {
        "module": module,
        "feature_package": fp,
        "purpose": _arch_purpose(ws, module, fp),
        "statements": statements,
        "dropped": dropped,
        "legacy_entry_points": entries,
        "tables": tables,
        "gap_count": sum(len(s["gaps"]) for s in statements),
        "target": _target_layout(target_root, module, fp),
    }


# ---------------------------------------------------------------- plan verification


def _product_texts(plan: dict[str, Any]) -> list[tuple[str, str]]:
    """(where, text) for every field a product manager reads."""
    out = [("why", plan["why"]), ("title", plan["title"])]
    out += [(f"themes[{i}]", f"{t['name']} {t['summary']}") for i, t in enumerate(plan["themes"])]
    out += [(f"out_of_scope[{i}]", f"{o['item']} {o['reason']}") for i, o in enumerate(plan["out_of_scope"])]
    for i, d in enumerate(plan["decisions"]):
        out.append(
            (
                f"decisions[{i}]",
                " ".join(
                    [d["question"], d["why_it_matters"], *d["options"], d["recommendation"]]
                    + [d[k] for k in ("today", "decided_by", "decide_by", "if_unanswered") if d.get(k)]
                ),
            )
        )
    for i, f in enumerate(plan.get("planned_fixes", [])):
        out.append((f"planned_fixes[{i}]", f"{f['fix']} {f['today']} {f.get('area', '')}".strip()))
    out += [(f"delivery[{i}]", step) for i, step in enumerate(plan.get("delivery", []))]
    if plan.get("fixes_reviewed_by"):
        out.append(("fixes_reviewed_by", plan["fixes_reviewed_by"]))
    out += [(f"fix_area_reviewers[{a}]", who) for a, who in (plan.get("fix_area_reviewers") or {}).items()]
    for key in ("users", "data", "integrations", "report_domains"):
        out += [(f"impact.{key}", text) for text in plan["impact"][key]]
    out += [(f"glossary[{i}]", f"{g['term']} {g['meaning']}") for i, g in enumerate(plan.get("glossary", []))]
    return out


def verify_plan(
    plan: dict[str, Any], live: list[dict[str, Any]], dropped_ids: set[str] | None = None
) -> list[Finding]:
    """`dropped_ids` are retired/rejected statements of the package: only out_of_scope items may cite
    them (themes and decision/deferred references still require a live statement)."""
    from derive_spec.verify import _IMPL_DETAIL

    found = [error("E_SCHEMA", msg, pointer=ptr) for ptr, msg in schemas.errors(schemas.PROPOSAL_PLAN, plan)]
    if found:
        return found
    live_ids = {s["id"] for s in live}
    placed: dict[str, list[str]] = defaultdict(list)
    for theme in plan["themes"]:
        for sid in theme["statement_ids"]:
            placed[sid].append(theme["name"])
    for sid in sorted(set(placed) - live_ids):
        found.append(
            error("E_PLAN_UNKNOWN_ID", f"{sid} is not a live statement of this package", element=sid)
        )
    for sid in sorted(live_ids - set(placed)):
        found.append(error("E_PLAN_COVERAGE", "live statement belongs to no theme", element=sid))
    for sid, names in sorted(placed.items()):
        if len(names) > 1:
            found.append(
                error(
                    "E_PLAN_COVERAGE", f"statement is in {len(names)} themes: {', '.join(names)}", element=sid
                )
            )
    dropped = dropped_ids or set()
    referenced = {
        sid
        for group in ("decisions", "planned_fixes", "deferred_questions", "out_of_scope")
        for item in plan.get(group, [])
        for sid in item.get("statement_ids", [])
    }
    for sid in sorted(referenced - live_ids - dropped):
        found.append(
            error("E_PLAN_UNKNOWN_ID", f"{sid} is referenced but is not a live statement", element=sid)
        )
    misplaced = {
        sid
        for group in ("decisions", "planned_fixes", "deferred_questions")
        for item in plan.get(group, [])
        for sid in item.get("statement_ids", [])
    } - live_ids
    for sid in sorted(misplaced):
        found.append(
            error(
                "E_PLAN_UNKNOWN_ID",
                f"{sid} is not a live statement; only out_of_scope items may cite dropped statements",
                element=sid,
            )
        )
    for st in live:
        defects = len(st.get("suspected_defects", []))
        folded = len(st.get("folded_gaps", []))
        open_questions = len(st.get("gaps", [])) + len(st.get("prior_gaps", [])) + defects + folded
        if open_questions and st["id"] not in referenced:
            also = f", {defects} of them suspected defect(s)" if defects else ""
            also += f", {folded} from folded statements" if folded else ""
            found.append(
                error(
                    "E_PLAN_GAPS",
                    f"{open_questions} open question(s) (incl. ones from earlier versions{also}) not addressed "
                    "by a decision, planned fix, deferred question or out-of-scope item",
                    element=st["id"],
                )
            )
    for where, text in _product_texts(plan):
        for kind, pattern in _IMPL_DETAIL.items():
            hit = pattern.search(text)
            if hit:
                found.append(
                    error("E_PLAN_JARGON", f"{kind} '{hit.group(0)}' in product-facing text", pointer=where)
                )
        talk = TOOL_TALK.search(text)
        if talk and (where in ("why", "title") or where.startswith("themes")):
            found.append(
                error(
                    "E_PLAN_TOOL_TALK",
                    f"'{talk.group(0)}' — describe the business, not the tooling",
                    pointer=where,
                )
            )
    if len(re.findall(r"[.!?](\s|$)", plan["why"])) > 3:
        found.append(warn("W_PLAN_WHY_LONG", "Why should be one to three sentences", pointer="why"))
    return found


def _dropped_ids(ws: Workspace, module: str, fp: str) -> set[str]:
    ledger = Ledger.load(ws)
    return {
        sid
        for sid, entry in ledger.entries.items()
        if "id" in entry
        and (entry.get("module"), entry.get("feature_package")) == (module, fp)
        and entry.get("status") in ("retired", "rejected")
    }


def submit_plan(ws: Workspace, plan: dict[str, Any], dry_run: bool = False) -> dict[str, Any]:
    module, fp = plan.get("module"), plan.get("feature_package")
    live = live_statements(ws, module, fp) if module and fp else []
    dropped = _dropped_ids(ws, module, fp) if module and fp else set()
    findings = verify_plan(plan, live, dropped)
    ok = not any(f.level == "ERROR" for f in findings)
    if ok and not dry_run:
        with ws.lock():
            atomic_write_json(plan_path(ws, module, fp), plan)
    return {
        "ok": ok,
        "dry_run": dry_run,
        "stored": ok and not dry_run,
        "findings": [f.to_dict() for f in findings],
    }


# ---------------------------------------------------------------- rendering


def _ordered(
    plan: dict[str, Any], live: list[dict[str, Any]]
) -> list[tuple[dict[str, Any], list[dict[str, Any]]]]:
    by_id = {s["id"]: s for s in live}
    return [(t, [by_id[sid] for sid in sorted(t["statement_ids"]) if sid in by_id]) for t in plan["themes"]]


def _titles(ids: list[str], by_id: dict[str, dict[str, Any]]) -> str:
    return "; ".join(f"“{by_id[i]['title']}”" for i in ids if i in by_id)


_PERSISTENCE_VERBS = re.compile(
    r"\b(deleted|removed|saved|created|recorded|completed|emailed|sent|marked)\b", re.I
)


def _test_kind(st: dict[str, Any]) -> str:
    # Business rules persist or refuse state and need service+db — the H2 integration test. A pure
    # sign-in/permission gate (kind=authorization whose scenarios assert nothing persists) is
    # web-layer and gets the @WebMvcTest slice; the moment a scenario asserts something saved,
    # deleted or emailed, a mocked-service slice cannot verify it and it gets the H2 test instead.
    if st["kind"] == "authorization" and not any(
        _PERSISTENCE_VERBS.search(f"{sc['when']} {sc['then']}") for sc in st["scenarios"]
    ):
        return "@WebMvcTest slice (with method security enabled)"
    return "H2 @SpringBootTest"


def proposal_md(plan: dict[str, Any], live: list[dict[str, Any]], fct: dict[str, Any], change: str) -> str:
    key = f"{plan['module']}/{plan['feature_package']}"
    lines = [f"# Proposal: {plan['title']}", "", "## Why", "", plan["why"], ""]
    if plan.get("glossary"):
        lines += ["## Terms", ""]
        lines += [f"- **{g['term']}** — {g['meaning']}" for g in plan["glossary"]]
        lines.append("")
    lines += ["## What Changes", ""]
    if plan["decisions"] or plan.get("planned_fixes"):
        lines += [
            "Behavior carries over from the current system except where a planned fix or a decision below "
            "says otherwise.",
            "",
        ]
    for theme, _members in _ordered(plan, live):
        where = " (built in the new screens)" if _is_frontend(theme) else ""
        lines.append(f"- **{theme['name']}**{where} — {theme['summary']}{_decision_pointer(plan, theme)}")
    if plan.get("delivery"):
        lines += ["", "## When Users Get It", ""]
        lines += [f"{n}. {step}" for n, step in enumerate(plan["delivery"], start=1)]
    contract = [s for _theme, members in _ordered(plan, live) for s in members if s.get("priority") == "P0"]
    if contract:
        lines += [
            "",
            "## Behavior Contract",
            "",
            "These requirements must keep working exactly as specified: getting one wrong would defeat what the "
            "system is for, or be costly or hard to undo.",
            "",
        ]
        lines += [f"- {s['title']}{_statement_pointer(plan, s['id'])}" for s in contract]
    lines += [
        "",
        "## Capabilities",
        "",
        "### New Capabilities",
        "",
        f"- `{key}`: {fct.get('purpose') or plan['themes'][0]['summary']}",
        "",
        "### Modified Capabilities",
        "",
        "- None.",
        "",
        "## Impact",
        "",
    ]
    impact = plan["impact"]
    for label, items in (
        ("Users and roles", impact["users"]),
        ("Data", impact["data"]),
        ("Integrations", impact["integrations"]),
        ("Report domains", impact["report_domains"]),
    ):
        lines.append(f"- **{label}**")
        lines += [f"  - {item}" for item in items] or ["  - None."]
    lines += ["", "## Out of Scope", ""]
    for item in plan["out_of_scope"]:
        lines.append(f"- **{item['item']}** — {item['reason']}")
    lines += ["", "## Decisions Needed", ""]
    if plan["decisions"]:
        lines.append(
            "Product choices only you can make — the affected requirements are listed in design.md "
            "(Product Decisions and the Requirements They Affect)."
        )
        lines.append("")
        for n, d in enumerate(plan["decisions"], start=1):
            lines += [f"{n}. **{d['question']}**", *_decision_lines(d, "   ")]
    else:
        lines.append("- None.")
    fixes = plan.get("planned_fixes") or []
    if fixes:
        lines += ["", "## Fixes We Will Make Unless You Object", ""]
        lines.append("Probable defects in the current system that the new one corrects by default.")
        if plan.get("fixes_reviewed_by"):
            lines.append(f"Who may object: {plan['fixes_reviewed_by']}")
        for area, items in _fixes_by_area(fixes):
            lines.append("")
            if area:
                lines += [f"### {area}", ""]
                who = (plan.get("fix_area_reviewers") or {}).get(area)
                if who:
                    lines += [f"Who may object: {who}", ""]
            lines += [f"- **F{n}. {f['fix']}** Today: {f['today']}" for n, f in items]
    return "\n".join(lines).rstrip() + "\n"


def design_md(plan: dict[str, Any], live: list[dict[str, Any]], fct: dict[str, Any]) -> str:
    d = plan["design"]
    by_id = {s["id"]: s for s in live}
    lines = [f"# Design: {plan['title']}", "", "## Context", "", d["context"], ""]
    entries = fct.get("legacy_entry_points") or []
    if entries:
        lines += ["Legacy behavior covered (ChemReview):", ""]
        for e in entries:
            where = ", ".join(e["paths"]) or e["id"]
            methods = "/".join(e["methods"]) if e["methods"] else e["kind"]
            lines.append(f"- {methods} `{where}`")
        lines.append("")
    target = fct.get("target")
    if target:
        lines += [f"Target package in tsca-api: `{target['package_dir']}`", ""]
        for sub, classes in sorted(target["files"].items()):
            lines.append(f"- `{sub}`: " + ", ".join(f"`{c}`" for c in classes))
        if target["tests"]:
            lines.append("- existing tests: " + ", ".join(f"`{Path(t).name}`" for t in target["tests"]))
        siblings = target.get("module_packages") or {}
        for name in ("gateways", "api"):
            if name in siblings:
                lines.append(f"- module's `{name}` package: " + ", ".join(f"`{c}`" for c in siblings[name]))
        rest = sorted(set(siblings) - {"gateways", "api"})
        if rest:
            lines.append(
                "- other module packages: "
                + ", ".join(f"`{name}` ({len(siblings[name])} classes)" for name in rest)
            )
        lines.append("")
    lines += ["## Goals / Non-Goals", "", "### Goals", ""]
    lines += [f"- {g}" for g in d["goals"]]
    lines += ["", "### Non-Goals", ""]
    lines += [f"- {g}" for g in d["non_goals"]] or ["- None beyond the proposal's Out of Scope."]
    lines += ["", "## Decisions", ""]
    for dec in d["decisions"]:
        lines += [f"### {dec['decision']}", "", dec["rationale"], "", "Alternatives considered:", ""]
        lines += [f"- {a}" for a in dec["alternatives"]]
        lines.append("")
    if plan["decisions"]:
        lines += ["## Product Decisions and the Requirements They Affect", ""]
        for n, pending in enumerate(plan["decisions"], start=1):
            lines += [
                f"### {n}. {pending['question']}",
                "",
                pending["why_it_matters"],
                "",
                *_decision_lines(pending, ""),
                f"- Affects: {_titles(pending['statement_ids'], by_id)}",
                "",
            ]
    if plan.get("planned_fixes"):
        lines += ["## Planned Fixes and the Requirements They Affect", ""]
        for area, items in _fixes_by_area(plan["planned_fixes"]):
            if area:
                lines += [f"### {area}", ""]
            for n, fix in items:
                lines.append(
                    f"- **F{n}. {fix['fix']}** Today: {fix['today']} Affects: "
                    f"{_titles(fix['statement_ids'], by_id)}"
                )
            lines.append("")
    lines += _rule_details(plan, live)
    lines += ["## Risks / Trade-offs", ""]
    lines += [f"- [{r['risk']}] → {r['mitigation']}" for r in d["risks"]]
    lines += ["", "## Migration Plan", ""]
    lines += [f"{n}. {step}" for n, step in enumerate(d["migration"], start=1)]
    lines += ["", "## Payload and Schema Notes", ""]
    lines += [f"- {p}" for p in d["payload_shapes"]]
    lines.append(
        f"- Schema changes: {d['schema_changes']} (any migration goes to the sibling `tsca-db` repo)."
    )
    lines += ["", "## Open Questions", ""]
    deferred = plan.get("deferred_questions") or []
    lines += [f"- {q['question']} (affects {_titles(q['statement_ids'], by_id)})" for q in deferred] or [
        "- None that can wait; see proposal.md Decisions Needed."
    ]
    lines += [
        "",
        "## Traceability",
        "",
        f"Every requirement traces to the legacy source lines it was derived from, with content hashes, in "
        f"`traceability/{plan['module']}/{plan['feature_package']}.json`.",
    ]
    return "\n".join(lines).rstrip() + "\n"


def tasks_md(plan: dict[str, Any], live: list[dict[str, Any]], fct: dict[str, Any]) -> str:
    target = (fct.get("target") or {}).get("package_dir") or f"{plan['module']}/{plan['feature_package']}"
    lines = ["# Tasks", ""]
    group = 0
    gates = _gates(plan)
    fixes = plan.get("planned_fixes") or []
    if plan["decisions"] or fixes:
        group += 1
        parts = []
        if plan["decisions"]:
            parts.append(f"the {len(plan['decisions'])} decisions in proposal.md (Decisions Needed)")
        if fixes:
            parts.append(f"the {len(fixes)} planned fixes (Fixes We Will Make Unless You Object)")
        lines += [f"## {group}. Ratify the open product decisions", ""]
        dates = (
            " set the date of each delivery step and each decision's deadline,"
            if plan.get("delivery")
            else ""
        )
        lines.append(
            f"- [ ] {group}.1 Hold the ratification meeting: walk through {' and '.join(parts)},{dates} record "
            "each answer or objection beside it in design.md, and verify every requirement a decision or fix "
            "gates still matches the recorded answer — any requirement it overturns is updated in the spec "
            "delta before its theme is built"
        )
        lines += [f"  - {line}" for line in _who_answers(plan)]
        lines.append("")
    setup = plan.get("setup_tasks") or []
    if setup:
        group += 1
        lines += [f"## {group}. Setup and conventions", ""]
        for n, task in enumerate(setup, start=1):
            lines.append(f"- [ ] {group}.{n} {task['task']} — verify: {task['verify']}")
        lines.append("")
    for theme, members in _ordered(plan, live):
        group += 1
        if _is_frontend(theme):
            # Screen behavior: nothing changes in this repo, so no src task and no suite run — the task is
            # the hand-over, verified against the scenarios with the front-end team.
            lines += [f"## {group}. {theme['name']} (front end)", ""]
            for n, st in enumerate(members, start=1):
                scenarios = ", ".join(f"“{name}”" for name in st["scenario_names"])
                lines.append(
                    f"- [ ] {group}.{n} Hand “{st['title']}” to the front-end team and verify with them that "
                    f"the screen meets the scenarios {scenarios}{_gate_suffix(gates, st['id'])}"
                )
            lines.append("")
            continue
        lines += [f"## {group}. {theme['name']}", ""]
        n = 0
        for st in members:
            n += 1
            scenarios = ", ".join(f"“{name}”" for name in st["scenario_names"])
            action = "Confirm existing behavior for" if st.get("handoff") == "satisfied" else "Implement"
            lines.append(
                f"- [ ] {group}.{n} {action} “{st['title']}” in `{target}` and verify with "
                f"{_test_kind(st)} tests for the scenarios {scenarios}{_gate_suffix(gates, st['id'])}"
            )
        n += 1
        lines += [f"- [ ] {group}.{n} Run `{VERIFY_CMD}` and verify the full suite passes", ""]
    return "\n".join(lines).rstrip() + "\n"


def _is_frontend(theme: dict[str, Any]) -> bool:
    return theme.get("layer") == "frontend"


def _gate_suffix(gates: dict[str, list[str]], sid: str) -> str:
    if not gates.get(sid):
        return ""
    return (
        f" — as settled by {' and '.join(gates[sid])} (where the settled behavior differs from these "
        "scenarios, test the settled behavior)"
    )


def _gates(plan: dict[str, Any]) -> dict[str, list[str]]:
    """statement id -> the decisions ("decision 3") and planned fixes ("planned fix F2") that may change
    what gets built for it; tasks carry these so a task never contradicts a recommendation."""
    gates: dict[str, list[str]] = defaultdict(list)
    for n, decision in enumerate(plan["decisions"], start=1):
        for sid in decision["statement_ids"]:
            gates[sid].append(f"decision {n}")
    for n, fix in enumerate(plan.get("planned_fixes", []), start=1):
        for sid in fix["statement_ids"]:
            gates[sid].append(f"planned fix F{n}")
    return gates


def _decision_lines(d: dict[str, Any], indent: str) -> list[str]:
    """A decision readable on its own: today's behavior, options one per line, recommendation, decider."""
    lines = [f"{indent}- Today: {d['today']}"] if d.get("today") else []
    lines.append(f"{indent}- Options:")
    lines += [f"{indent}  - {option}" for option in d["options"]]
    lines.append(f"{indent}- Recommended: {d['recommendation']}")
    who = " — ".join(x for x in (d.get("decided_by"), d.get("decide_by")) if x)
    if who:
        lines.append(f"{indent}- Decided by: {who}")
    if d.get("if_unanswered"):
        lines.append(f"{indent}- If not answered in time: {d['if_unanswered']}")
    return lines


def _decision_pointer(plan: dict[str, Any], theme: dict[str, Any]) -> str:
    """' *Decisions 2 and 4 may change this.*' for a What Changes bullet whose requirements a decision gates,
    so a reader of What Changes alone never takes a pending choice as settled."""
    ids = set(theme["statement_ids"])
    hits = [n for n, d in enumerate(plan["decisions"], start=1) if ids & set(d["statement_ids"])]
    if not hits:
        return ""
    if len(hits) == 1:
        return f" *Decision {hits[0]} may change this.*"
    listed = ", ".join(str(n) for n in hits[:-1]) + f" and {hits[-1]}"
    return f" *Decisions {listed} may change this.*"


def _statement_pointer(plan: dict[str, Any], sid: str) -> str:
    """' *Decision 2 may change this. Planned fix F3 changes this.*' for one requirement (the contract line)."""
    decisions = [n for n, d in enumerate(plan["decisions"], start=1) if sid in d["statement_ids"]]
    fixes = [n for n, f in enumerate(plan.get("planned_fixes", []), start=1) if sid in f["statement_ids"]]
    parts = []
    if decisions:
        listed = ", ".join(str(n) for n in decisions[:-1]) + (" and " if len(decisions) > 1 else "")
        word = "Decisions" if len(decisions) > 1 else "Decision"
        parts.append(f"{word} {listed}{decisions[-1]} may change this.")
    if fixes:
        listed = ", ".join(f"F{n}" for n in fixes[:-1]) + (" and " if len(fixes) > 1 else "")
        word = "Planned fixes" if len(fixes) > 1 else "Planned fix"
        verb = "change" if len(fixes) > 1 else "changes"
        parts.append(f"{word} {listed}F{fixes[-1]} {verb} this.")
    return f" *{' '.join(parts)}*" if parts else ""


def _answers(plan: dict[str, Any], sid: str) -> str:
    """Which plan items answer a statement's suspected defect, e.g. 'planned fix F3 and decision 2'."""
    found = [f"decision {n}" for n, d in enumerate(plan["decisions"], start=1) if sid in d["statement_ids"]]
    found += [
        f"planned fix F{n}"
        for n, f in enumerate(plan.get("planned_fixes", []), start=1)
        if sid in f["statement_ids"]
    ]
    if any(sid in q["statement_ids"] for q in plan.get("deferred_questions", [])):
        found.append("a deferred question (Open Questions)")
    if any(sid in o.get("statement_ids", []) for o in plan.get("out_of_scope", [])):
        found.append("an out-of-scope item (proposal.md)")
    return " and ".join(found) if found else "nothing in the plan yet"


def _rule_details(plan: dict[str, Any], live: list[dict[str, Any]]) -> list[str]:
    """``## Rule Details``: worked example, parameters and edge cases per requirement that has a rule card;
    a suspected defect points at the plan item that answers it, so a developer builds the decided behavior."""
    carded = [s for _theme, members in _ordered(plan, live) for s in members if s.get("rule_card")]
    if not carded:
        return []
    lines = [
        "## Rule Details",
        "",
        "Worked examples, values and edge cases for the requirements that have them. Example values are "
        "illustrative; parameters and edge cases are grounded in the legacy code.",
        "",
    ]
    for st in carded:
        card = st["rule_card"]
        lines += [f"### {st['title']}", ""]
        example = card.get("example")
        if example:
            lines.append(
                f"- **Example (illustrative values):** Given {example['given']}; when {example['when']}; "
                f"then {example['then']}."
            )
        if card.get("edge_cases"):
            lines.append("- **Edge cases:**")
            lines += [f"  - {case}" for case in card["edge_cases"]]
        if card.get("suspected_defect"):
            lines.append(f"- **Suspected defect:** answered by {_answers(plan, st['id'])}.")
        if card.get("parameters"):
            if lines[-1] != "":
                lines.append("")
            lines += ["| Parameter | Value |", "|---|---|"]
            lines += [
                f"| {p['name'].replace('|', chr(92) + '|')} | {p['value'].replace('|', chr(92) + '|')} |"
                for p in card["parameters"]
            ]
        lines.append("")
    return lines


def _who_answers(plan: dict[str, Any]) -> list[str]:
    """Who the ratification meeting needs, one line per decision and per fix area (free-text roles do not
    dedupe, so each is listed beside what it answers rather than joined into one sentence)."""
    out = [
        f"Decision {n} ({d['question']}): {d['decided_by']}"
        for n, d in enumerate(plan["decisions"], start=1)
        if d.get("decided_by")
    ]
    out += [f"Fixes, {area}: {who}" for area, who in (plan.get("fix_area_reviewers") or {}).items()]
    if plan.get("planned_fixes") and plan.get("fixes_reviewed_by"):
        out.append(f"Other fixes: {plan['fixes_reviewed_by']}")
    return out


def _fixes_by_area(fixes: list[dict[str, Any]]) -> list[tuple[str, list[tuple[int, dict[str, Any]]]]]:
    """Group planned fixes under their `area` heading in first-appearance order; each keeps its F-number
    from list order (tasks and spec notes cite it). Fixes without an area come first, ungrouped."""
    groups: dict[str, list[tuple[int, dict[str, Any]]]] = {}
    for n, fix in enumerate(fixes, start=1):
        groups.setdefault(fix.get("area") or "", []).append((n, fix))
    return sorted(groups.items(), key=lambda kv: kv[0] != "")


def requirement_notes(plan: dict[str, Any]) -> dict[str, list[str]]:
    """Per-requirement notes for the spec delta: pending decisions, spec-affecting open questions, and
    front-end ownership — so a requirement that states verified legacy behavior never reads as
    contradicting the plan."""
    notes: dict[str, list[str]] = defaultdict(list)
    for n, decision in enumerate(plan["decisions"], start=1):
        for sid in decision["statement_ids"]:
            notes[sid].append(
                f"Pending decision {n}: “{decision['question']}” (proposal.md, Decisions Needed). This "
                "requirement records the verified legacy behavior; the decision may change it."
            )
    for n, fix in enumerate(plan.get("planned_fixes", []), start=1):
        for sid in fix["statement_ids"]:
            notes[sid].append(
                f"Planned fix F{n}: “{fix['fix']}” (proposal.md, Fixes We Will Make Unless You Object). This "
                "requirement records the verified legacy behavior; build the fixed behavior unless the "
                "product owner objects."
            )
    for question in plan.get("deferred_questions", []):
        if question.get("spec_affecting"):
            for sid in question["statement_ids"]:
                notes[sid].append(
                    f"Open question: “{question['question']}” (design.md, Open Questions). This requirement "
                    "records the verified legacy behavior; the answer may adjust it."
                )
    for theme in plan["themes"]:
        if _is_frontend(theme):
            for sid in theme["statement_ids"]:
                notes[sid].append(
                    "Screen behavior: the new front end implements this requirement; design.md says where "
                    "its data comes from."
                )
    return dict(notes)


def statements_by_theme(plan: dict[str, Any], statements: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Spec-delta order: theme order, then id; statements outside the plan keep id order at the end."""
    order = {sid: (i, sid) for i, t in enumerate(plan["themes"]) for sid in t["statement_ids"]}
    return sorted(statements, key=lambda s: order.get(s["id"], (len(plan["themes"]), s["id"])))


def render_package(
    base: Path, plan: dict[str, Any], live: list[dict[str, Any]], fct: dict[str, Any], change: str
) -> list[Path]:
    from derive_spec.workspace import atomic_write_text

    enriched = [{**s, "scenario_names": [sc["name"] for sc in s["scenarios"]]} for s in live]
    by_fact = {s["id"]: s for s in fct.get("statements", [])}
    for s in enriched:  # ledger-side data the renderers need, taken from the computed facts
        fact = by_fact.get(s["id"], {})
        s["handoff"] = fact.get("handoff")
        s["priority"] = (fact.get("priority") or {}).get("value", "unrated")
        s["rule_card"] = fact.get("rule_card") or {}
    files = {
        "proposal.md": proposal_md(plan, enriched, fct, change),
        "design.md": design_md(plan, enriched, fct),
        "tasks.md": tasks_md(plan, enriched, fct),
    }
    written = []
    for name, text in files.items():
        atomic_write_text(base / name, text)
        written.append(base / name)
    return written


# ---------------------------------------------------------------- the rubric


def check(ws: Workspace, root: Path, module: str, fp: str, change: str) -> list[Finding]:
    """The definition of done for one package: OpenSpec's artifact contract, the target repo's rules, and
    the two readers. Errors fail the package; warnings are worth fixing."""
    from derive_spec.verify import _IMPL_DETAIL, _verify_impl_detail

    found: list[Finding] = []
    plan = load_plan(ws, module, fp)
    live = live_statements(ws, module, fp)
    if plan is None:
        return [
            error(
                "P_NO_PLAN",
                "no proposal plan; write one and `derive-spec proposal submit` it",
                element=change,
            )
        ]
    found += verify_plan(plan, live, _dropped_ids(ws, module, fp))
    base = root / "openspec" / "changes" / change
    texts = {}
    for name in ("proposal.md", "design.md", "tasks.md"):
        path = base / name
        if not path.exists():
            found.append(
                error("P_MISSING_ARTIFACT", f"{name} is missing; run `derive-spec render`", element=change)
            )
        else:
            texts[name] = path.read_text(encoding="utf-8")
    proposal = texts.get("proposal.md", "")
    if proposal:
        for section in (
            "## Why",
            "## What Changes",
            "## Capabilities",
            "## Impact",
            "## Out of Scope",
            "## Decisions Needed",
        ):
            if section not in proposal:
                found.append(error("P_PROPOSAL_SECTION", f"proposal.md lacks '{section}'", element=change))
        bullets = re.findall(
            r"^- \*\*", proposal.split("## What Changes", 1)[-1].split("## Capabilities", 1)[0], re.M
        )
        if len(bullets) > MAX_WHAT_CHANGES:
            found.append(
                error(
                    "P_WHAT_CHANGES_LONG",
                    f"{len(bullets)} What Changes bullets; a PM reads ≤{MAX_WHAT_CHANGES}",
                )
            )
        # OpenSpec's "keep it concise (1-2 pages)" governs the core narrative; the extra sections the
        # target repo's rules demand (Terms, Out of Scope, Decisions Needed) are shape-checked instead.
        core = ""
        for sect in ("## Why", "## What Changes", "## Capabilities", "## Impact"):
            if sect in proposal:
                core += proposal.split(sect, 1)[-1].split("\n## ", 1)[0] + " "
        words = len(core.split())
        if words > MAX_PROPOSAL_WORDS:
            found.append(
                warn(
                    "P_PROPOSAL_LONG",
                    f"proposal.md's core narrative (Why, What Changes, Capabilities, Impact) is {words} "
                    f"words (~2 pages is ≤{MAX_PROPOSAL_WORDS}); move detail to design.md",
                )
            )
        for kind, pattern in _IMPL_DETAIL.items():
            hit = pattern.search(proposal)
            if hit:
                found.append(error("P_PROPOSAL_JARGON", f"{kind} '{hit.group(0)}' in proposal.md"))
    design = texts.get("design.md", "")
    if design:
        for section in (
            "## Context",
            "## Goals / Non-Goals",
            "## Decisions",
            "## Risks / Trade-offs",
            "## Migration Plan",
            "## Open Questions",
        ):
            if section not in design:
                found.append(error("P_DESIGN_SECTION", f"design.md lacks '{section}'"))
        if "tsca-db" not in design:
            found.append(error("P_DESIGN_SCHEMA", "design.md must say schema changes go to the tsca-db repo"))
        if plan.get("decisions") and "## Product Decisions" not in design:
            found.append(
                error(
                    "P_DESIGN_SECTION",
                    "design.md lacks '## Product Decisions and the Requirements They Affect'",
                )
            )
    tasks = texts.get("tasks.md", "")
    if tasks:
        groups = re.split(r"^## ", tasks, flags=re.M)[1:]
        if not groups:
            found.append(error("P_TASKS_GROUPS", "tasks.md needs numbered '## N. Group' headings"))
        for g in groups:
            head = g.splitlines()[0]
            if not re.match(r"\d+\. ", head):
                found.append(error("P_TASKS_GROUPS", f"group heading '{head}' is not numbered"))
            boxes = re.findall(r"^- \[ \] (\S+) (.*)$", g, re.M)
            if not boxes:
                found.append(error("P_TASKS_EMPTY", f"group '{head}' has no tasks"))
            for num, text in boxes:
                if not re.match(r"\d+\.\d+$", num):
                    found.append(error("P_TASKS_NUMBER", f"task '{num} {text[:40]}' is not numbered N.M"))
                if "verify" not in text.lower():
                    found.append(error("P_TASKS_VERIFY", f"task {num} does not state how to verify it"))
            if "Implement" in g and VERIFY_CMD not in g:
                found.append(
                    error("P_TASKS_SUITE", f"group '{head}' changes src but never runs `{VERIFY_CMD}`")
                )
    impl = [s["id"] for s in live if _verify_impl_detail(s)]
    if impl:
        found.append(
            error(
                "P_SPEC_IMPL_DETAIL",
                f"{len(impl)} requirement(s) written in legacy mechanics: {', '.join(impl[:12])}",
            )
        )
    ledger = Ledger.load(ws)
    labels = {s["id"]: (ledger.entries[s["id"]].get("quality") or {}).get("label") for s in live}
    unlabelled = [sid for sid, lab in labels.items() if lab is None]
    if unlabelled:
        found.append(
            warn(
                "P_QUALITY_UNJUDGED",
                f"{len(unlabelled)} requirement(s) have no quality label; run `derive-spec judge`",
            )
        )
    detail = [sid for sid, lab in labels.items() if lab == "implementation_detail"]
    if live and len(detail) / len(live) > MAX_IMPL_DETAIL_SHARE:
        found.append(
            error(
                "P_SPEC_QUALITY",
                f"{len(detail)}/{len(live)} requirements judged implementation detail (max {MAX_IMPL_DETAIL_SHARE:.0%})",
            )
        )
    addressed = {
        sid
        for item in plan.get("out_of_scope", []) + plan.get("decisions", []) + plan.get("planned_fixes", [])
        for sid in item.get("statement_ids", [])
    }
    quirks = [sid for sid, lab in labels.items() if lab == "legacy_quirk" and sid not in addressed]
    if quirks:
        found.append(
            error(
                "P_SPEC_QUIRK",
                f"probable legacy defects stated as requirements with no decision: {', '.join(quirks)}",
            )
        )
    long_reqs = [s["id"] for s in live if len(s["requirement"]) > 500]
    if long_reqs:
        found.append(error("P_SPEC_LENGTH", f"requirement text over 500 characters: {', '.join(long_reqs)}"))
    found += _contract_findings(ws, ledger, live, proposal)
    return found


def _referee_findings(ledger: Ledger, live: list[dict[str, Any]], p0: list[dict[str, Any]]) -> list[Finding]:
    """Referee and P0-panel coverage (warnings), and P0 statements the referee or the panel disputes that no
    person has accepted since (P_CONTRACT_DISPUTED, an error)."""
    from derive_spec.review import disputed_unresolved

    found: list[Finding] = []
    unrefereed = [s["id"] for s in live if referee_of(ledger.entries[s["id"]], s) is None]
    if unrefereed:
        found.append(
            warn(
                "P_REFEREE_MISSING",
                f"{len(unrefereed)} requirement(s) have no current referee verdict; run the derive-spec-referee skill",
            )
        )
    incomplete = [s["id"] for s in p0 if len(panel_of(ledger.entries[s["id"]], s)) < 2]
    if incomplete:
        found.append(
            warn(
                "P_P0_PANEL_MISSING",
                f"P0 requirement(s) without both panel answers: {', '.join(incomplete)}",
            )
        )
    for s in p0:
        if disputed_unresolved(ledger.entries[s["id"]], s):
            found.append(
                error(
                    "P_CONTRACT_DISPUTED",
                    "a Behavior Contract requirement is disputed by the referee or the P0 panel and no person has "
                    "accepted it since; revise it, or review it with `derive-spec review set --status accepted`",
                    element=s["id"],
                )
            )
    return found


def _contract_findings(
    ws: Workspace, ledger: Ledger, live: list[dict[str, Any]], proposal: str
) -> list[Finding]:
    """The Behavior Contract stays complete and on reviewed statements; priority coverage is reported.
    ``ValueError`` when ``p0_share_max`` is not a number in (0, 1] (a usage error)."""
    from derive_spec.config import load as load_config
    from derive_spec.config import p0_share_max

    share_max = p0_share_max(load_config(ws.root))
    found: list[Finding] = []
    from derive_spec.config import judge_counts_for

    judge_counts = judge_counts_for(ws.root)
    p0 = [s for s in live if priority_of(ledger.entries[s["id"]], judge_counts)["value"] == "P0"]
    review = {s["id"]: (ledger.entries[s["id"]].get("review") or {}).get("status") for s in live}
    if p0:
        section = proposal.split("## Behavior Contract", 1)[1].split("\n## ", 1)[0] if proposal else ""
        if proposal and "## Behavior Contract" not in proposal:
            found.append(
                error(
                    "P_CONTRACT_SECTION",
                    f"{len(p0)} P0 requirement(s) but proposal.md has no '## Behavior Contract'; run `derive-spec render`",
                )
            )
        elif proposal:
            missing = [s["id"] for s in p0 if f"- {s['title']}" not in section]
            if missing:
                found.append(
                    error(
                        "P_CONTRACT_SECTION",
                        f"the Behavior Contract omits P0 requirement(s) {', '.join(missing)}; run `derive-spec render`",
                    )
                )
        for s in p0:
            if review[s["id"]] == "needs-edits":
                found.append(
                    error(
                        "P_CONTRACT_NEEDS_EDITS",
                        "a P0 requirement in the Behavior Contract was reviewed as needs-edits; revise it first",
                        element=s["id"],
                    )
                )
        unreviewed = [s["id"] for s in p0 if review[s["id"]] is None]
        if unreviewed:
            found.append(
                warn(
                    "P_CONTRACT_UNREVIEWED",
                    f"P0 requirement(s) with no review mark: {', '.join(unreviewed)}",
                )
            )
        if live and len(p0) / len(live) > share_max:
            found.append(
                warn(
                    "P_P0_SHARE",
                    f"{len(p0)}/{len(live)} requirements are P0 (over p0_share_max {share_max:g}); re-rate the "
                    "ones whose failure would not defeat the system's purpose",
                )
            )
    found += _referee_findings(ledger, live, p0)
    unrated = [
        s["id"] for s in live if priority_of(ledger.entries[s["id"]], judge_counts)["value"] == "unrated"
    ]
    if unrated:
        found.append(
            warn(
                "P_PRIORITY_UNRATED",
                f"{len(unrated)} requirement(s) have no priority; set it in a `revise:` draft or with "
                "`derive-spec review set --priority`",
            )
        )
    return found
