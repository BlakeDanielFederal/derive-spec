"""The judge: does the cited code actually *support* the claim, not merely exist?

The verifier proves grounding (citations are real, in-context, literals present). Support is semantic, so
Phase 8 asks a **local** Ollama "System One" decision model (Ollama 0.35+, ``POST /v1/systemone``) — never
a remote API or the host agent. Each statement gets one request with two questions:

- ``verdict`` (choice): supported / partially_supported / unsupported / contradicted.
- ``support`` (noul): probability that every literal and behavioral claim is directly evidenced.

A verdict of ``supported`` flips the ledger status ``verified → judged``; anything else keeps ``verified``
so the statement stays in the review queue with priority (see ``derive_spec.review``).

A second request per statement asks the ``quality`` question: is the requirement a business rule, an
implementation detail of the legacy code, or a legacy quirk (probable defect) written as if required?
Its state is the requirement text **only** and its criteria carry worked examples — on the pilot that setup
scored 12/13 against 9/13 without examples, and scenarios (full of legacy URLs and wrapper classes) drowned
the signal. Examples come from statements a reviewer promoted (``review set --quality L --example``) first,
then the packaged ``judge_examples.json``; the statement being judged is never its own example. The label
lands in ``entry["quality"]``, separate from ``entry["judge"]``, so either pass can run alone.

Transport is an injected callable so tests never touch the network; the default uses only ``urllib`` and
``socket``:

- ``OLLAMA_HOST`` (default ``http://localhost:11434``), ``DERIVE_SPEC_JUDGE_MODEL`` (default ``nimble``).
  Fully local: the decision model runs on this machine's Ollama. A ``:cloud`` model (e.g. ``clef:cloud``)
  is still called through the local server, which forwards it to ollama.com — that needs Ollama 0.40.5+
  signed in to ollama.com, and the requirement text and cited code leave the machine.
- connect timeout 5 s (a pre-flight socket connect that yields a "start Ollama" message on refusal),
  read timeout 300 s (decision models are slow on multi-range evidence).
- an HTTP error from the server surfaces the server's own message (e.g. a cloud model on an Ollama too old to
  forward it), not a misleading "cannot reach".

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

QUALITY_LABELS = ("business_rule", "implementation_detail", "legacy_quirk")
QUALITY_INSTRUCTIONS = (
    "This requirement was extracted from legacy code to guide a rewrite. Classify what kind of "
    "statement it is, judging only the requirement."
)
QUALITY_DESCRIPTIONS = {
    "business_rule": "Domain behavior the rewrite must preserve, stated in business terms.",
    "implementation_detail": (
        "Describes how the legacy code is built (framework, transactions, class or enum names, URLs, "
        "UI widget request parameters, response wrapper objects) rather than what the business needs."
    ),
    "legacy_quirk": (
        "Describes behavior that looks like a defect or accident (inconsistent counts, missing guards, "
        "silent null or empty responses) as if it were required."
    ),
}
PRIORITY_LABELS = ("P0", "P1", "P2")
PRIORITY_INSTRUCTIONS = (
    "This requirement was extracted from legacy code to guide a rewrite. Rate how much it matters, judging only "
    "the requirement."
)
PRIORITY_DESCRIPTIONS = {
    "P0": (
        "Critical: the system's purpose depends on it, or a wrong result is costly or irreversible (it moves "
        "money, enforces a legal or regulatory duty, guards data integrity, security or safety, or is the central "
        "decision the system exists to make)."
    ),
    "P1": "Ordinary behavior the rewrite must keep, but a mistake is visible and recoverable.",
    "P2": "Display or convenience: formatting, ordering, remembered choices.",
}
MAX_EXAMPLES_PER_LABEL = 3
DEFAULT_EXAMPLES_FILE = Path(__file__).with_name("judge_examples.json")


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
    except urllib.error.HTTPError as exc:  # the server answered: report what it said, not "cannot reach"
        raise JudgeError(_refused(url, exc, payload.get("model", _env_model()))) from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        msg = _failed(url, exc) if isinstance(exc, json.JSONDecodeError) else _unreachable(url, exc).args[0]
        raise JudgeError(msg) from exc


def _unreachable(url: str, exc: Exception) -> JudgeError:
    return JudgeError(
        f"cannot reach the Ollama judge at {url} ({exc}). Start Ollama and pull the model "
        f"(`ollama serve`, `ollama pull {_env_model()}`), then retry."
    )


def _refused(url: str, exc: urllib.error.HTTPError, model: str) -> str:
    try:
        said = json.loads(exc.read().decode("utf-8")).get("error") or str(exc)
    except (ValueError, OSError, AttributeError):
        said = str(exc)
    hint = (
        " Cloud decision models are forwarded by the local server only from Ollama 0.40.5 on, signed in to "
        "ollama.com: update the Ollama app and run `ollama signin`, or set DERIVE_SPEC_JUDGE_MODEL to a local "
        "model such as nimble."
        if str(model).endswith("cloud")
        else f" Check that `ollama pull {model}` succeeded."
    )
    return f"the judge at {url} refused the request for {model}: {said}.{hint}"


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
    """Write ``entry["judge"]`` (and ``status``) to the ledger under the workspace lock; returns the entry.

    A statement rejected (``review set --status rejected``) while the judge was asking is left as it
    lies: a tombstone wins over an in-flight verdict."""
    from derive_spec.store import _now

    with ws.lock():
        ledger = Ledger.load(ws)
        entry = ledger.entries.get(statement_id)
        if not entry or "id" not in entry:
            raise KeyError(f"unknown statement id {statement_id!r} in the ledger")
        if entry.get("status") == "rejected":
            return entry
        entry["judge"] = dict(judge)
        if judge.get("verdict") == "supported":
            entry["status"] = "judged"  # anything else stays `verified` (and keeps its review-queue place)
        entry["updated"] = _now()
        entry["history"].append({"at": entry["updated"], "status": entry["status"], "by": "judge"})
        ledger.save(ws)
        return entry


def _statement_for(ws: Workspace, entry: dict[str, Any]) -> dict[str, Any] | None:
    from derive_spec.store import load_doc

    doc = load_doc(ws, entry["module"], entry["feature_package"])
    return next((s for s in doc["statements"] if s["id"] == entry["id"]), None)


# ---------------------------------------------------------------- quality: examples, packet, record


def load_examples(ws: Workspace, exclude: str | None = None) -> dict[str, list[str]]:
    """Requirement texts per quality label, up to MAX_EXAMPLES_PER_LABEL each: statements a reviewer
    promoted (``review.example``, newest first), then the packaged defaults. ``exclude`` keeps the
    statement being judged (or evaluated) out of its own examples."""
    defaults = json.loads(DEFAULT_EXAMPLES_FILE.read_text(encoding="utf-8"))
    promoted: dict[str, list[str]] = {label: [] for label in QUALITY_LABELS}
    entries = [
        e
        for e in Ledger.load(ws).entries.values()
        if "id" in e and e["id"] != exclude and (e.get("review") or {}).get("example")
    ]
    for entry in sorted(entries, key=lambda e: e["review"].get("at", ""), reverse=True):
        label = entry["review"].get("quality")
        statement = _statement_for(ws, entry) if label in promoted else None
        if statement is not None:
            promoted[label].append(statement["requirement"])
    return {
        label: (promoted[label] + list(defaults.get(label, [])))[:MAX_EXAMPLES_PER_LABEL]
        for label in QUALITY_LABELS
    }


def load_priority_examples(ws: Workspace, exclude: str | None = None) -> dict[str, list[str]]:
    """Requirement texts per priority, up to MAX_EXAMPLES_PER_LABEL each: statements a person rated
    (``review set --priority``, newest first, never ``exclude``), then the packaged defaults."""
    defaults = json.loads(DEFAULT_EXAMPLES_FILE.read_text(encoding="utf-8")).get("priority", {})
    rated: dict[str, list[str]] = {label: [] for label in PRIORITY_LABELS}
    entries = [
        e
        for e in Ledger.load(ws).entries.values()
        if "id" in e and e["id"] != exclude and (e.get("review") or {}).get("priority") in PRIORITY_LABELS
    ]
    for entry in sorted(entries, key=lambda e: e["review"].get("at", ""), reverse=True):
        statement = _statement_for(ws, entry)
        if statement is not None:
            rated[entry["review"]["priority"]].append(statement["requirement"])
    return {
        label: (rated[label] + list(defaults.get(label, [])))[:MAX_EXAMPLES_PER_LABEL]
        for label in PRIORITY_LABELS
    }


def _criteria(descriptions: dict[str, str], examples: dict[str, list[str]] | None) -> dict[str, str]:
    out = {}
    for label, text in descriptions.items():
        shown = (examples or {}).get(label) or []
        listed = "".join(f"\n- {req}" for req in shown)
        out[label] = text + (f" Examples:{listed}" if shown else "")
    return out


def priority_packet(
    requirement: str, examples: dict[str, list[str]] | None, model: str | None = None
) -> dict:
    """The priority request: like the quality question, the state is the requirement text only."""
    return {
        "model": model or _env_model(),
        "state": {"requirement": requirement},
        "questions": {
            "priority": {
                "type": "choice",
                "instructions": PRIORITY_INSTRUCTIONS,
                "criteria": _criteria(PRIORITY_DESCRIPTIONS, examples),
            }
        },
    }


def parse_priority(response: dict[str, Any], model: str) -> dict[str, Any]:
    answers = response.get("answers", response.get("questions", {}))
    answer = answers.get("priority") if isinstance(answers, dict) else None
    if not isinstance(answer, dict) or answer.get("choice") not in PRIORITY_LABELS:
        raise JudgeError(f"unrecognized priority answer: {response!r:.200}")
    return {
        "model": model,
        "label": answer["choice"],
        "confidence": answer.get("confidence"),
        "probabilities": answer.get("probabilities", {}),
    }


def record_judge_priority(ws: Workspace, statement_id: str, rating: dict[str, Any]) -> dict[str, Any]:
    """Write ``entry["judge_priority"]`` under the workspace lock; never changes the status or the drafted or
    person's priority. A rejected statement is left untouched (the tombstone wins)."""
    from derive_spec.store import _now

    with ws.lock():
        ledger = Ledger.load(ws)
        entry = ledger.entries.get(statement_id)
        if not entry or "id" not in entry:
            raise KeyError(f"unknown statement id {statement_id!r} in the ledger")
        if entry.get("status") == "rejected":
            return entry
        entry["judge_priority"] = dict(rating)
        entry["updated"] = _now()
        entry["history"].append(
            {
                "at": entry["updated"],
                "status": entry["status"],
                "by": "judge:priority",
                "label": rating["label"],
            }
        )
        ledger.save(ws)
        return entry


def priority_pending(ws: Workspace) -> list[str]:
    """Live statements without a judge priority yet, in id order."""
    return sorted(
        sid
        for sid, e in Ledger.load(ws).entries.items()
        if "id" in e and e.get("status") in ("verified", "judged", "accepted") and not e.get("judge_priority")
    )


def quality_criteria(examples: dict[str, list[str]] | None) -> dict[str, str]:
    """Label descriptions with the examples appended as a list (requirement texts carry their own quotes)."""
    out = {}
    for label in QUALITY_LABELS:
        shown = (examples or {}).get(label) or []
        listed = "".join(f"\n- {text}" for text in shown)
        out[label] = QUALITY_DESCRIPTIONS[label] + (f" Examples:{listed}" if shown else "")
    return out


def quality_packet(
    requirement: str,
    examples: dict[str, list[str]] | None,
    model: str | None = None,
    evidence: str | None = None,
) -> dict[str, Any]:
    """The quality request: state is the requirement text only (scenarios drown the signal).
    ``evidence`` (the cited lines behind the requirement) is added only when the caller asks
    for it — ``judge --quality-evidence`` — so a decision model can read the code that
    justifies the requirement, not just its text."""
    state: dict[str, Any] = {"requirement": requirement}
    if evidence:
        state["evidence"] = evidence
    return {
        "model": model or _env_model(),
        "state": state,
        "questions": {
            "quality": {
                "type": "choice",
                "instructions": QUALITY_INSTRUCTIONS,
                "criteria": quality_criteria(examples),
            }
        },
    }


def parse_quality(response: dict[str, Any], model: str) -> dict[str, Any]:
    answers = response.get("answers", response.get("questions", {}))
    answer = answers.get("quality") if isinstance(answers, dict) else None
    if not isinstance(answer, dict) or answer.get("choice") not in QUALITY_LABELS:
        raise JudgeError(f"unrecognized quality answer: {response!r:.200}")
    return {
        "model": model,
        "label": answer["choice"],
        "confidence": answer.get("confidence"),
        "probabilities": answer.get("probabilities", {}),
    }


def record_quality(ws: Workspace, statement_id: str, quality: dict[str, Any]) -> dict[str, Any]:
    """Write ``entry["quality"]`` under the workspace lock; the status is never changed by a label.

    A rejected statement is left untouched — the tombstone wins over an in-flight label."""
    from derive_spec.store import _now

    with ws.lock():
        ledger = Ledger.load(ws)
        entry = ledger.entries.get(statement_id)
        if not entry or "id" not in entry:
            raise KeyError(f"unknown statement id {statement_id!r} in the ledger")
        if entry.get("status") == "rejected":
            return entry
        entry["quality"] = dict(quality)
        entry["updated"] = _now()
        entry["history"].append(
            {
                "at": entry["updated"],
                "status": entry["status"],
                "by": "judge:quality",
                "label": quality["label"],
            }
        )
        ledger.save(ws)
        return entry


def quality_pending(ws: Workspace) -> list[str]:
    """Live statements (verified or judged) that have no quality label yet, in id order."""
    return sorted(
        sid
        for sid, e in Ledger.load(ws).entries.items()
        if "id" in e and e.get("status") in ("verified", "judged") and not e.get("quality")
    )


# ---------------------------------------------------------------- requests


def _ask(packet: dict[str, Any], *, transport: Transport | None, host: str | None) -> dict[str, Any]:
    url = host or _env_host()
    ask = transport or default_transport
    try:
        return ask(f"{url.rstrip('/')}/v1/systemone", packet)
    except JudgeError:
        raise
    except OSError as exc:  # ConnectionRefusedError, socket timeouts, ...
        raise _unreachable(url, exc) from exc
    except json.JSONDecodeError as exc:
        raise JudgeError(_failed(url, exc)) from exc


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _ask_verdict(
    ws: Workspace,
    candidate: Candidate,
    *,
    transport: Transport | None,
    model: str | None,
    host: str | None,
    dry_run: bool,
) -> dict[str, Any]:
    packet = judge_packet(candidate, model=model)
    response = _ask(packet, transport=transport, host=host)
    try:
        judge = parse_response(response, packet["model"])
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        raise JudgeError(f"unrecognized judge response: {exc}") from exc
    judge["at"] = _now_iso()
    if not dry_run:
        record_verdict(ws, candidate.id, judge)
    return judge


def _ask_quality(
    ws: Workspace,
    statement_id: str,
    requirement: str,
    *,
    transport: Transport | None,
    model: str | None,
    host: str | None,
    dry_run: bool,
    use_examples: bool = True,
    evidence: str | None = None,
) -> dict[str, Any]:
    examples = load_examples(ws, exclude=statement_id) if use_examples else None
    packet = quality_packet(requirement, examples, model=model, evidence=evidence)
    quality = parse_quality(_ask(packet, transport=transport, host=host), packet["model"])
    quality["at"] = _now_iso()
    if not dry_run:
        record_quality(ws, statement_id, quality)
    return quality


def _ask_priority(
    ws: Workspace,
    statement_id: str,
    requirement: str,
    *,
    transport: Transport | None,
    model: str | None,
    host: str | None,
    dry_run: bool,
    use_examples: bool = True,
) -> dict[str, Any]:
    examples = load_priority_examples(ws, exclude=statement_id) if use_examples else None
    packet = priority_packet(requirement, examples, model=model)
    rating = parse_priority(_ask(packet, transport=transport, host=host), packet["model"])
    rating["at"] = _now_iso()
    if not dry_run:
        record_judge_priority(ws, statement_id, rating)
    return rating


# ---------------------------------------------------------------- entry points


def judge_statement(
    ws: Workspace,
    source_root: Path,
    statement_id: str,
    *,
    transport: Transport | None = None,
    model: str | None = None,
    host: str | None = None,
    dry_run: bool = False,
    quality_evidence: bool = False,
) -> dict[str, Any]:
    """Ask the judge about one statement (verdict + support, then quality): returns
    ``{model, verdict, support, confidence, at, quality}``.

    Unless ``dry_run``, both answers are recorded on the ledger (``supported`` flips the status to
    ``judged``). ``transport`` is injectable so tests never touch the network. ``quality_evidence``
    adds the cited lines to the quality question's state (the verdict question always gets them)."""
    entry = Ledger.load(ws).entries.get(statement_id)
    if not entry or "id" not in entry:
        raise KeyError(f"unknown statement id {statement_id!r} in the ledger")
    statement = _statement_for(ws, entry)
    if statement is None:
        raise KeyError(f"statement {statement_id!r} is not in its feature-package doc (retired?)")
    candidate = Candidate(
        id=statement_id,
        module=entry["module"],
        feature_package=entry["feature_package"],
        statement=statement,
        evidence_text=evidence_text(statement, source_root),
    )
    opts = {"transport": transport, "model": model, "host": host, "dry_run": dry_run}
    judge = _ask_verdict(ws, candidate, **opts)
    quality_opts = {**opts, "evidence": candidate.evidence_text if quality_evidence else None}
    quality = _ask_quality(ws, statement_id, statement["requirement"], **quality_opts)
    rating = _ask_priority(ws, statement_id, statement["requirement"], **opts)
    return {**judge, "quality": quality, "priority": rating}


def judge_pending(
    ws: Workspace,
    source_root: Path,
    *,
    transport: Transport | None = None,
    model: str | None = None,
    host: str | None = None,
    limit: int | None = None,
    dry_run: bool = False,
    quality_only: bool = False,
    quality_evidence: bool = False,
    priority_only: bool = False,
) -> list[dict[str, Any]]:
    """Verdicts for every unjudged candidate, then quality labels, then priorities for every live statement
    without one, in id order; stops on the first judge error so the caller can surface it. ``quality_only``
    skips the verdict pass (labels the statements judged before the quality question existed);
    ``priority_only`` asks only the priority question (back-fills statements drafted before priority existed).
    ``quality_evidence`` adds the cited lines to every quality question's state."""
    opts = {"transport": transport, "model": model, "host": host, "dry_run": dry_run}
    results: dict[str, dict[str, Any]] = {}
    if not (quality_only or priority_only):
        todo = candidates(ws, source_root)
        for candidate in todo[:limit] if limit is not None else todo:
            results[candidate.id] = {"id": candidate.id, "judge": _ask_verdict(ws, candidate, **opts)}
    # dry runs record nothing, so the verdict pass's statements still show up as quality-pending
    ledger = Ledger.load(ws)
    todo_quality = [] if priority_only else quality_pending(ws)
    if limit is not None:
        todo_quality = todo_quality[:limit]
    for sid in todo_quality:
        statement = _statement_for(ws, ledger.entries[sid])
        if statement is None:
            continue
        evidence = evidence_text(statement, source_root) if quality_evidence else None
        quality_opts = {**opts, "evidence": evidence}
        quality = _ask_quality(ws, sid, statement["requirement"], **quality_opts)
        results.setdefault(sid, {"id": sid})["quality"] = quality
    todo_priority = [] if quality_only else priority_pending(ws)
    if limit is not None:
        todo_priority = todo_priority[:limit]
    for sid in todo_priority:
        statement = _statement_for(ws, ledger.entries[sid])
        if statement is None:
            continue
        results.setdefault(sid, {"id": sid})["priority"] = _ask_priority(
            ws, sid, statement["requirement"], **opts
        )
    return [results[sid] for sid in sorted(results)]


def eval_priority(
    ws: Workspace,
    labels: dict[str, str] | None = None,
    *,
    transport: Transport | None = None,
    model: str | None = None,
    host: str | None = None,
    use_examples: bool = True,
) -> dict[str, Any]:
    """Accuracy of the priority question against people's ratings: ``review.priority`` plus ``labels`` (id →
    P0/P1/P2, which win). Leave-one-out: no statement is its own example. Writes nothing."""
    ledger = Ledger.load(ws)
    truth = {
        sid: e["review"]["priority"]
        for sid, e in ledger.entries.items()
        if "id" in e and (e.get("review") or {}).get("priority") in PRIORITY_LABELS
    }
    for sid, label in (labels or {}).items():
        if label not in PRIORITY_LABELS:
            raise ValueError(f"{sid}: unknown priority {label!r}; use: {', '.join(PRIORITY_LABELS)}")
        truth[sid] = label
    confusion = {t: {p: 0 for p in PRIORITY_LABELS} for t in PRIORITY_LABELS}
    rows = []
    for sid in sorted(truth):
        entry = ledger.entries.get(sid)
        statement = _statement_for(ws, entry) if entry and "id" in entry else None
        if statement is None:
            continue
        got = _ask_priority(
            ws,
            sid,
            statement["requirement"],
            transport=transport,
            model=model,
            host=host,
            dry_run=True,
            use_examples=use_examples,
        )
        confusion[truth[sid]][got["label"]] += 1
        rows.append(
            {"id": sid, "truth": truth[sid], "predicted": got["label"], "confidence": got["confidence"]}
        )
    correct = sum(r["truth"] == r["predicted"] for r in rows)
    return {
        "question": "priority",
        "examples": use_examples,
        "n": len(rows),
        "correct": correct,
        "accuracy": round(correct / len(rows), 3) if rows else None,
        "per_label": {
            label: {"n": sum(confusion[label].values()), "correct": confusion[label][label]}
            for label in PRIORITY_LABELS
        },
        "confusion": confusion,
        "rows": rows,
    }


def eval_quality(
    ws: Workspace,
    labels: dict[str, str] | None = None,
    *,
    transport: Transport | None = None,
    model: str | None = None,
    host: str | None = None,
    use_examples: bool = True,
) -> dict[str, Any]:
    """Accuracy of the quality question against human labels: ``review.quality`` marks plus ``labels``
    (id → label, which win). Leave-one-out: no statement is its own example. Writes nothing."""
    ledger = Ledger.load(ws)
    truth = {
        sid: e["review"]["quality"]
        for sid, e in ledger.entries.items()
        if "id" in e and (e.get("review") or {}).get("quality") in QUALITY_LABELS
    }
    for sid, label in (labels or {}).items():
        if label not in QUALITY_LABELS:
            raise ValueError(f"{sid}: unknown quality label {label!r}; use: {', '.join(QUALITY_LABELS)}")
        truth[sid] = label
    confusion = {t: {p: 0 for p in QUALITY_LABELS} for t in QUALITY_LABELS}
    rows = []
    for sid in sorted(truth):
        entry = ledger.entries.get(sid)
        statement = _statement_for(ws, entry) if entry and "id" in entry else None
        if statement is None:
            continue
        got = _ask_quality(
            ws,
            sid,
            statement["requirement"],
            transport=transport,
            model=model,
            host=host,
            dry_run=True,
            use_examples=use_examples,
        )
        confusion[truth[sid]][got["label"]] += 1
        rows.append(
            {"id": sid, "truth": truth[sid], "predicted": got["label"], "confidence": got["confidence"]}
        )
    correct = sum(r["truth"] == r["predicted"] for r in rows)
    return {
        "examples": use_examples,
        "n": len(rows),
        "correct": correct,
        "accuracy": round(correct / len(rows), 3) if rows else None,
        "per_label": {
            label: {
                "n": sum(confusion[label].values()),
                "correct": confusion[label][label],
            }
            for label in QUALITY_LABELS
        },
        "confusion": confusion,
        "rows": rows,
    }
