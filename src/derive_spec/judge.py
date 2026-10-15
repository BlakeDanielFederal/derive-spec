"""The judge: does the cited code actually *support* the claim, not merely exist?

The verifier proves grounding (citations are real, in-context, literals present). Support is semantic, so
Phase 8 asks a **local** Ollama "System One" decision model (Ollama 0.35+, ``POST /v1/systemone``) — never
a remote API or the host agent. Each statement gets one request with two questions:

- ``verdict`` (choice): supported / partially_supported / unsupported / contradicted.
- ``support`` (noul): probability that every literal and behavioral claim is directly evidenced.

A verdict of ``supported`` flips the ledger status ``verified → judged``; anything else keeps ``verified``
so the statement stays in the review queue with priority (see ``derive_spec.review``). Transport is an
injected callable so tests never touch the network; the default uses only ``urllib`` and ``socket``:

- ``OLLAMA_HOST`` (default ``http://localhost:11434``), ``DERIVE_SPEC_JUDGE_MODEL`` (default ``nimble``).
- connect timeout 5 s (a pre-flight socket connect that yields a "start Ollama" message on refusal),
  read timeout 300 s (local models are slow on multi-range evidence).

The caller (``cli.py``) maps :class:`JudgeError` to a usage-class exit (2) via its own ``fail()``.
"""

from __future__ import annotations

import json
import os
import socket
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from derive_spec import textio
from derive_spec.store import Ledger
from derive_spec.workspace import Workspace

DEFAULT_HOST = "http://localhost:11434"
DEFAULT_MODEL = "nimble"
CONNECT_TIMEOUT_S = 5
READ_TIMEOUT_S = 300
STATE_CHAR_CAP = 6_000  # keep the cited-evidence window bounded; anchors are preserved on overflow
CONTEXT_LINES = 3  # lines kept around each anchor when a range overflows

#: ``judge(host=..., transport=...)`` injection point: ``(url, payload) -> parsed JSON response body``.
Transport = Callable[[str, dict[str, Any]], dict[str, Any]]

VERDICT_INSTRUCTIONS = (
    "Does the cited code fully support every claim in the requirement? Judge only what the cited lines "
    "show; do not use knowledge from outside the code. Pick exactly one label."
)
VERDICT_CRITERIA = {
    "supported": (
        "The cited code directly implements every behavioral claim and every literal (message text, "
        "numbers, limits) in the requirement and its scenarios."
    ),
    "partially_supported": (
        "Most claims are implemented in the cited code, but at least one claim concerns behavior the "
        "cited lines do not show."
    ),
    "unsupported": (
        "The cited code does not implement the requirement's claims; nothing contradicts them either, "
        "the behavior simply is not evidenced here."
    ),
    "contradicted": (
        "The cited code behaves differently from what the requirement or a scenario claims (different "
        "condition, different message, different outcome)."
    ),
}
SUPPORT_INSTRUCTIONS = (
    "True when every literal and behavioral claim in the requirement is directly evidenced by the cited "
    "code. False when any claim rests on code outside the citation, on an assumption, or contradicts it."
)
SUPPORT_CRITERIA = {
    "false": "At least one claim in the requirement or scenarios is not directly evidenced by the cited code.",
    "true": "Every claim, including quoted literals and numbers, is directly evidenced by the cited code.",
}


class JudgeError(RuntimeError):
    """Unreachable judge, malformed answer, or unknown statement — the CLI maps this to a usage error."""


@dataclass
class Candidate:
    """A ledger entry ready for judgement, with its statement and (possibly truncated) cited text."""

    id: str
    module: str
    feature_package: str
    statement: dict[str, Any]
    evidence_text: str


def _env_host() -> str:
    return os.environ.get("OLLAMA_HOST", DEFAULT_HOST).rstrip("/")


def _env_model() -> str:
    return os.environ.get("DERIVE_SPEC_JUDGE_MODEL", DEFAULT_MODEL)


def candidates(ws: Workspace, source_root: Path, ledger: Ledger | None = None) -> list[Candidate]:
    """Verified statements with no judge verdict and no review mark yet (they are the judge's worklist)."""
    from derive_spec.store import load_doc

    ledger = ledger or Ledger.load(ws)
    out: list[Candidate] = []
    for sid, entry in sorted(ledger.entries.items()):
        if entry.get("status") != "verified" or "id" not in entry:
            continue
        if entry.get("judge") or entry.get("review"):
            continue
        doc = load_doc(ws, entry["module"], entry["feature_package"])
        statement = next((s for s in doc["statements"] if s["id"] == sid), None)
        if statement is None:
            continue
        out.append(
            Candidate(
                id=sid,
                module=entry["module"],
                feature_package=entry["feature_package"],
                statement=statement,
                evidence_text=evidence_text(statement, source_root),
            )
        )
    return out


def evidence_text(statement: dict[str, Any], source_root: Path, cap: int = STATE_CHAR_CAP) -> str:
    """Numbered cited lines per range (real file line numbers), capped around the anchors on overflow."""
    blocks: list[str] = []
    for ev in statement["evidence"]:
        path = Path(source_root) / ev["file"]
        if not path.exists():
            blocks.append(f"--- {ev['file']} (file missing) ---")
            continue
        lines = textio.read_lines(path)
        start, end = ev["start_line"], min(ev["end_line"], len(lines))
        selected = list(range(start, end + 1))
        note = f"{ev['file']}:{ev['start_line']}-{ev['end_line']}"
        if len(_numbered(lines, selected, gap_note=True)) > cap:
            selected = _anchor_window(lines, start, end, ev.get("anchors", []))
            note += f" (anchor-centered excerpt of {ev['start_line']}-{ev['end_line']})"
        blocks.append(f"--- {note} ---\n" + _numbered(lines, selected, gap_note=True))
    text = "\n\n".join(blocks)
    if len(text) > cap:  # last resort after anchor windowing: cut hard, keep the model honest about it
        text = text[:cap].rstrip() + "\n… (truncated)"
    return text


def _numbered(lines: list[str], selected: list[int], gap_note: bool = False) -> str:
    out: list[str] = []
    prev: int | None = None
    for n in selected:
        if gap_note and prev is not None and n > prev + 1:
            out.append(f"… ({n - prev - 1} lines omitted) …")
        out.append(f"{n}: {lines[n - 1]}")
        prev = n
    return "\n".join(out)


def _anchor_window(lines: list[str], start: int, end: int, anchors: list[str]) -> list[int]:
    """The union of ±CONTEXT_LINES windows around the lines containing the anchors (fallback: first line)."""
    keep: set[int] = set()
    for anchor in anchors:
        norm = textio.normalize_ws(anchor)
        hits = [n for n in range(start, end + 1) if norm in textio.normalize_ws(lines[n - 1])]
        if not hits and len(norm.split()) > 1:  # multi-line anchors: match on the joined window text
            joined = " ".join(textio.normalize_ws(lines[n - 1]) for n in range(start, end + 1))
            if norm in joined:  # spread over lines; keep everything (rare, capped harder below)
                hits = [start]
        if not hits:
            continue
        for hit in hits:
            keep.update(range(max(start, hit - CONTEXT_LINES), min(end, hit + CONTEXT_LINES) + 1))
    if not keep:
        keep = set(range(start, min(start + 2 * CONTEXT_LINES, end) + 1))
    return sorted(keep)


def judge_packet(candidate: Candidate, model: str | None = None) -> dict[str, Any]:
    """The System One request body: requirement + scenarios + cited lines in ``state``, two questions."""
    st = candidate.statement
    return {
        "model": model or _env_model(),
        "state": {
            "statement_id": candidate.id,
            "title": st.get("title", ""),
            "requirement": st["requirement"],
            "scenarios": [
                {"name": sc.get("name", ""), "when": sc.get("when", ""), "then": sc.get("then", "")}
                for sc in st["scenarios"]
            ],
            "evidence": candidate.evidence_text,
        },
        "questions": {
            "verdict": {"type": "choice", "instructions": VERDICT_INSTRUCTIONS, "criteria": VERDICT_CRITERIA},
            "support": {"type": "noul", "instructions": SUPPORT_INSTRUCTIONS, "criteria": SUPPORT_CRITERIA},
        },
    }


def default_transport(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    """POST to the System One endpoint. Connect failures surface as clear JudgeError setup guidance."""
    if "://" not in url:
        url = "http://" + url
    parts = urlsplit(url)
    host, port = parts.hostname or "localhost", parts.port or (443 if parts.scheme == "https" else 80)
    try:
        socket.create_connection((host, port), timeout=CONNECT_TIMEOUT_S).close()
    except OSError as exc:
        raise _unreachable(url, exc) from exc
    request = urllib.request.Request(  # `url` is already the full endpoint (caller appends /v1/systemone)
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=READ_TIMEOUT_S) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        msg = _failed(url, exc) if isinstance(exc, json.JSONDecodeError) else _unreachable(url, exc).args[0]
        raise JudgeError(msg) from exc


def _unreachable(url: str, exc: Exception) -> JudgeError:
    return JudgeError(
        f"cannot reach the Ollama judge at {url} ({exc}). Start Ollama and pull the model "
        f"(`ollama serve`, `ollama pull {_env_model()}`), then retry."
    )


def _failed(url: str, exc: Exception) -> str:
    return (
        f"the judge at {url} failed: {exc}. Start Ollama and pull the model "
        f"(`ollama pull {_env_model()}`), then retry."
    )


def parse_response(response: dict[str, Any], model: str) -> dict[str, Any]:
    """Extract the judge record ``{model, verdict, support, confidence}`` from a System One reply."""
    questions = response.get("questions", response.get("answers", {}))
    if isinstance(questions, list):  # some frontends answer as a list of {name, ...}
        questions = {q.get("name", q.get("question")): q for q in questions}
    if not isinstance(questions, dict) or "verdict" not in questions or "support" not in questions:
        raise JudgeError(
            f"unrecognized judge response (need answers for 'verdict' and 'support'): {response!r:.200}"
        )
    verdict = questions["verdict"].get("choice")
    if verdict not in VERDICT_CRITERIA:
        raise JudgeError(f"judge returned an unknown verdict label: {verdict!r}")
    support = questions["support"].get("noul")
    if not isinstance(support, (int, float)):
        raise JudgeError(f"judge returned no support probability: {questions['support']!r:.200}")
    return {
        "model": model,
        "verdict": verdict,
        "support": round(float(support), 4),
        "confidence": questions["verdict"].get("confidence"),
    }


def record_verdict(ws: Workspace, statement_id: str, judge: dict[str, Any]) -> dict[str, Any]:
    """Write ``entry["judge"]`` (and ``status``) to the ledger under the workspace lock; returns the entry."""
    from derive_spec.store import _now

    with ws.lock():
        ledger = Ledger.load(ws)
        entry = ledger.entries.get(statement_id)
        if not entry or "id" not in entry:
            raise KeyError(f"unknown statement id {statement_id!r} in the ledger")
        entry["judge"] = dict(judge)
        if judge.get("verdict") == "supported":
            entry["status"] = "judged"  # anything else stays `verified` (and keeps its review-queue place)
        entry["updated"] = _now()
        entry["history"].append({"at": entry["updated"], "status": entry["status"], "by": "judge"})
        ledger.save(ws)
        return entry


def judge_statement(
    ws: Workspace,
    source_root: Path,
    statement_id: str,
    *,
    transport: Transport | None = None,
    model: str | None = None,
    host: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Ask the judge about one statement: returns ``{id, verdict, support, confidence}``.

    Unless ``dry_run``, the verdict is recorded on the ledger (``supported`` flips the status to
    ``judged``). ``transport`` is injectable so tests never touch the network.
    """
    from derive_spec.store import load_doc

    ledger = Ledger.load(ws)
    entry = ledger.entries.get(statement_id)
    if not entry or "id" not in entry:
        raise KeyError(f"unknown statement id {statement_id!r} in the ledger")
    doc = load_doc(ws, entry["module"], entry["feature_package"])
    statement = next((s for s in doc["statements"] if s["id"] == statement_id), None)
    if statement is None:
        raise KeyError(f"statement {statement_id!r} is not in its feature-package doc (retired?)")
    candidate = Candidate(
        id=statement_id,
        module=entry["module"],
        feature_package=entry["feature_package"],
        statement=statement,
        evidence_text=evidence_text(statement, source_root),
    )
    return _ask_and_record(ws, candidate, transport=transport, model=model, host=host, dry_run=dry_run)[
        "judge"
    ]


def judge_pending(
    ws: Workspace,
    source_root: Path,
    *,
    transport: Transport | None = None,
    model: str | None = None,
    host: str | None = None,
    limit: int | None = None,
    dry_run: bool = False,
) -> list[dict[str, Any]]:
    """Judge every candidate in id order; stop on the first judge error so the caller can surface it."""
    results: list[dict[str, Any]] = []
    todo = candidates(ws, source_root)
    if limit is not None:
        todo = todo[:limit]
    for candidate in todo:
        results.append(
            _ask_and_record(ws, candidate, transport=transport, model=model, host=host, dry_run=dry_run)
        )
    return results


def _ask_and_record(
    ws: Workspace,
    candidate: Candidate,
    *,
    transport: Transport | None,
    model: str | None,
    host: str | None,
    dry_run: bool,
) -> dict[str, Any]:
    packet = judge_packet(candidate, model=model)
    url = host or _env_host()
    ask = transport or default_transport
    try:
        response = ask(f"{url.rstrip('/')}/v1/systemone", packet)
    except JudgeError:
        raise
    except OSError as exc:  # ConnectionRefusedError, socket timeouts, ...
        raise _unreachable(url, exc) from exc
    except json.JSONDecodeError as exc:
        raise JudgeError(_failed(url, exc)) from exc
    try:
        judge = parse_response(response, packet["model"])
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        raise JudgeError(f"unrecognized judge response from {url}: {exc}") from exc
    judge.update({"at": datetime.now(UTC).isoformat(timespec="seconds")})
    if not dry_run:
        record_verdict(ws, candidate.id, judge)
    return {"id": candidate.id, "judge": judge}
