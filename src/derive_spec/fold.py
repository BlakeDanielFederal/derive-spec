"""Folding duplicate statements: the same behavior drafted from several entry points becomes one statement.

``candidates`` groups live statements that share at least half of the smaller one's cited lines (FOLD_MIN_SHARE),
across packages, skipping
properties files (many statements quote the same message) and pairs the agent already answered
``keep_separate``. ``submit`` applies the agent's decision, like a retire decision: every item is checked
first (live ids, no conflicts, and a DIRECT overlap between each folded statement and the one kept), then all
of it is applied under one lock, or nothing. A folded statement is retired with ``folded_into``; the kept
entry records what it absorbed (title, requirement, gaps, suspected defect, reason), and the plan must still
answer those gaps and defects. The kept statement's text and verdicts never change.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from derive_spec import schemas
from derive_spec.findings import Finding, error
from derive_spec.store import Ledger, load_doc, rule_card_of
from derive_spec.workspace import Workspace, atomic_write_json

LIVE = ("verified", "judged", "accepted")
# Candidates link two statements only when their shared cited lines cover at least this share of the smaller
# statement's cited lines: duplicates cite mostly the same code, statements that merely call one helper share a
# sliver (on the pilot, "any overlap" chained a 10-line message builder into a group of 33).
FOLD_MIN_SHARE = 0.5


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _live(ws: Workspace, ledger: Ledger) -> dict[str, tuple[dict[str, Any], dict[str, Any]]]:
    """id -> (ledger entry, statement) for every live statement in the workspace."""
    out: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    docs: dict[tuple[str, str], dict[str, Any]] = {}
    for sid, entry in ledger.entries.items():
        if "id" not in entry or entry.get("status") not in LIVE:
            continue
        key = (entry["module"], entry["feature_package"])
        doc = docs.setdefault(key, load_doc(ws, *key))
        st = next((s for s in doc["statements"] if s["id"] == sid), None)
        if st is not None:
            out[sid] = (entry, st)
    return out


def _ranges(st: dict[str, Any]) -> list[tuple[str, int, int]]:
    return [
        (ev["file"], ev["start_line"], ev["end_line"])
        for ev in st["evidence"]
        if not ev["file"].endswith(".properties")
    ]


def overlaps(a: dict[str, Any], b: dict[str, Any]) -> list[str]:
    """``file:a-range overlaps b-range`` for every pair of cited ranges the two statements share."""
    return [
        f"{fa}:{sa}-{ea} overlaps {sb}-{eb}"
        for fa, sa, ea in _ranges(a)
        for fb, sb, eb in _ranges(b)
        if fa == fb and sa <= eb and sb <= ea
    ]


def _cited_lines(st: dict[str, Any]) -> set[tuple[str, int]]:
    return {(f, n) for f, s, e in _ranges(st) for n in range(s, e + 1)}


def similar(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """True when the cited lines a and b share cover at least FOLD_MIN_SHARE of the smaller one's lines."""
    la, lb = _cited_lines(a), _cited_lines(b)
    if not la or not lb:
        return False
    return len(la & lb) >= FOLD_MIN_SHARE * min(len(la), len(lb))


def _kept_apart(entry_a: dict[str, Any], b: str) -> bool:
    return any(item.get("id") == b for item in entry_a.get("keep_separate", []))


def candidates(ws: Workspace, module: str | None = None) -> list[dict[str, Any]]:
    """Groups of two or more live statements linked (transitively) when they share at least FOLD_MIN_SHARE of
    the smaller one's cited lines, with every member and every link's overlapping ranges; ``module`` is ``M``
    or ``M/FP`` and keeps groups touching it."""
    live = _live(ws, Ledger.load(ws))
    by_file: dict[str, list[str]] = {}
    for sid, (_entry, st) in live.items():
        for file in {f for f, _, _ in _ranges(st)}:
            by_file.setdefault(file, []).append(sid)
    parent = {sid: sid for sid in live}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    links: dict[tuple[str, str], list[str]] = {}
    for sids in by_file.values():
        sids = sorted(set(sids))
        for i, a in enumerate(sids):
            for b in sids[i + 1 :]:
                if (a, b) in links or _kept_apart(live[a][0], b) or _kept_apart(live[b][0], a):
                    continue
                shared = overlaps(live[a][1], live[b][1]) if similar(live[a][1], live[b][1]) else []
                if shared:
                    links[(a, b)] = shared
                    parent[find(a)] = find(b)
    groups: dict[str, list[str]] = {}
    for a, _b in links:
        groups.setdefault(find(a), [])
    for sid in live:
        if find(sid) in groups:
            groups[find(sid)].append(sid)
    out = []
    for members in groups.values():
        members = sorted(members)
        places = {f"{live[s][0]['module']}/{live[s][0]['feature_package']}" for s in members}
        if module and not any(p == module or p.startswith(f"{module}/") for p in places):
            continue
        out.append(
            {
                "members": [
                    {
                        "id": s,
                        "package": f"{live[s][0]['module']}/{live[s][0]['feature_package']}",
                        "title": live[s][1]["title"],
                        "requirement": live[s][1]["requirement"],
                    }
                    for s in members
                ],
                "overlaps": [
                    {"a": a, "b": b, "ranges": sorted(set(r))}
                    for (a, b), r in sorted(links.items())
                    if a in members and b in members
                ],
            }
        )
    return sorted(out, key=lambda g: g["members"][0]["id"])


def _checks(live: dict, submission: dict[str, Any]) -> list[Finding]:
    found: list[Finding] = []
    folds = submission.get("folds", [])
    kept = {f["keep"] for f in folds}
    seen: dict[str, int] = {}
    for n, item in enumerate(folds):
        for sid in [item["keep"], *item["fold"]]:
            if sid not in live:
                found.append(error("E_FOLD_UNKNOWN", f"{sid} is not a live statement", element=sid))
        for sid in item["fold"]:
            if sid == item["keep"]:
                found.append(error("E_FOLD_CONFLICT", f"{sid} is both kept and folded", element=sid))
            elif sid in seen and seen[sid] != n:
                found.append(error("E_FOLD_CONFLICT", f"{sid} appears in two folds", element=sid))
            elif sid in kept:
                found.append(error("E_FOLD_CONFLICT", f"{sid} is kept by another fold", element=sid))
            seen[sid] = n
            direct = sid in live and item["keep"] in live and sid != item["keep"]
            if direct and not overlaps(live[item["keep"]][1], live[sid][1]):
                found.append(
                    error(
                        "E_FOLD_NO_OVERLAP",
                        f"{sid} shares no cited range with {item['keep']}; fold only statements that cite the same code",
                        element=sid,
                    )
                )
    for item in submission.get("keep_separate", []):
        for sid in item["ids"]:
            if sid not in live:
                found.append(error("E_FOLD_UNKNOWN", f"{sid} is not a live statement", element=sid))
    return found


def submit(ws: Workspace, submission: dict[str, Any], dry_run: bool = False) -> dict[str, Any]:
    """Check every fold and keep-separate answer, then apply all of them under one lock (or nothing)."""
    errs = schemas.errors(schemas.FOLD_SUBMISSION, submission)
    if errs:
        found = [error("E_SCHEMA", f"{ptr}: {msg}") for ptr, msg in errs[:5]]
        return {"ok": False, "dry_run": dry_run, "applied": [], "findings": [f.to_dict() for f in found]}
    with ws.lock():
        ledger = Ledger.load(ws)
        live = _live(ws, ledger)
        found = _checks(live, submission)
        planned = [
            {"keep": item["keep"], "fold": item["fold"], "reason": item["reason"]}
            for item in submission.get("folds", [])
        ]
        separate = [
            {"ids": item["ids"], "reason": item["reason"]} for item in submission.get("keep_separate", [])
        ]
        if found or dry_run:
            return {
                "ok": not found,
                "dry_run": dry_run,
                "applied": [] if found else planned,
                "keep_separate": [] if found else separate,
                "findings": [f.to_dict() for f in found],
            }
        at = _now()
        docs: dict[tuple[str, str], dict[str, Any]] = {}
        for item in planned:
            keep_entry = live[item["keep"]][0]
            for sid in item["fold"]:
                entry, st = live[sid]
                key = (entry["module"], entry["feature_package"])
                doc = docs.setdefault(key, load_doc(ws, *key))
                doc["statements"] = [s for s in doc["statements"] if s["id"] != sid]
                entry["status"] = "retired"
                entry["folded_into"] = item["keep"]
                entry["updated"] = at
                entry["history"].append(
                    {
                        "at": at,
                        "status": "retired",
                        "by": "fold",
                        "why": f"folded into {item['keep']}: {item['reason']}",
                    }
                )
                keep_entry.setdefault("folded", []).append(
                    {
                        "id": sid,
                        "title": st["title"],
                        "requirement": st["requirement"],
                        "gaps": st.get("gaps", []),
                        "suspected_defect": rule_card_of(entry).get("suspected_defect"),
                        "reason": item["reason"],
                        "at": at,
                    }
                )
        for item in separate:
            a, b = item["ids"]
            for x, y in ((a, b), (b, a)):
                live[x][0].setdefault("keep_separate", []).append(
                    {"id": y, "reason": item["reason"], "at": at}
                )
        for (module, fp), doc in docs.items():
            atomic_write_json(ws.statements_file(module, fp), doc)
        ledger.save(ws)
    return {"ok": True, "dry_run": False, "applied": planned, "keep_separate": separate, "findings": []}
