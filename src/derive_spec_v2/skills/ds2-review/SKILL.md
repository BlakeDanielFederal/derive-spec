---
name: ds2-review
description: Answer the disposition packet for a ds2 run question by question — every rule that needs a person (suspected legacy bug, below-high confidence, an unjudged P0, carried answers from a prior run), shown with its legacy evidence, answered keep, change, skip or not-sure and recorded with ds2. Use when the user says "answer the packet", "review the flagged rules", "go through the disposition questions", or "carry the answers from the last run".
allowed-tools: Bash(ds2:*), Bash(uv run ds2:*), Read
license: Apache-2.0
compatibility: Requires the ds2 CLI (uv run ds2) and, for draft/prepare/handoff, openspec 1.15.0+.
metadata:
  author: derive-spec
  version: "1.0"
---

# ds2-review

The fifth stage, zero runner calls. ds2 flags the rules a person must decide from what it
recorded — never invented — and the operator answers each. The answers steer drafting:
`skip` leaves the rule out of scope, `change` becomes a design decision, `not-sure` an
open question, `keep` (the default for every unflagged rule) drafts it as extracted.

## When to use

- After `ds2-legacy-check` (or `ds2-sites` when legacy could not run), before drafting.
- To revisit answers; a changed answer after drafting means a redraft (`ds2-draft`).

## Rules

- Call ds2 as `ds2` (or `uv run ds2` in the ds2 checkout) with `--json`; exit 0
  continue, 1 show the findings and ask, 2 stop and report the setup error.
- Every answer is one `ds2 packet set` command. Never edit `DISPOSITION_PACKET.md` or
  `dispositions.json`; the markdown packet (`ds2 packet build`) is offered only when the
  operator asks for the file.
- Never answer for the operator, and never pre-answer carried agreements without the
  operator saying so.

## Preconditions

- `ds2 status --json`: `extract` and `group` done (the packet needs groups).

## Steps

1. A prior run of the same legacy code? Look for sibling runs with answers
   (`ds2 packet status <sibling> --json`, `totalDecided` above 0). If one exists, ask
   whether to carry its answers; the first call then adds `--carry-from <sibling>`.
2. `ds2 packet items <run> --json` (with `--group <slug>` when the operator wants one
   group at a time — offer it when more than 16 items need a call). Read `items[]`:
   `key`, `group`, `name`, `given`/`when`/`then`, `labels` (why a person is needed —
   "legacy contradicts this rule" when the legacy check failed on it),
   `disposition` (an answer already recorded), `carried` (a prior run's answers and
   whether they `agree`), `evidence` (the legacy check: `legacy` holds | contradicts |
   unchecked | broken, plus `coverage` and `mutation`). `clean` lists, per group, the
   rules nobody flagged; they stay `keep` unless the operator asks otherwise. If `scope`
   is not `all groups` without a `--group` from you, `packet.group` in
   `derive-spec.yaml` narrows every read: say so.
3. Ask, group by group, up to four items at a time. Each question shows the rule's name,
   Given/When/Then, its labels, carried answers, and its evidence; the options are keep,
   change, skip and not-sure. An item the legacy check already answered shows that
   answer and is asked only to confirm it.
4. For change, skip or not-sure, ask the note in a follow-up (one question per item):
   what the port should do instead, why it is out of scope, or what is unknown. The note
   is recorded word for word.
5. Record each answer: `ds2 packet set <run> <key> <disposition> --note "<note>"`
   (`--note` may be left out only for keep). Quote the note exactly.
6. `ds2 packet status <run> --json` — read back `totalDecided` and what is still open,
   and report it per group.
7. If `ds2 status --json` shows `propose` already done, or a finding is
   `W_CARRY_AFTER_PROPOSE`, the changed groups need a redraft: hand off to `ds2-draft`
   naming them.

## Interpreting findings

| Code | Meaning | Do |
|---|---|---|
| `W_PACKET_OPEN` | flagged rules have no answer yet | the questions above; drafting asks before going on without them |
| `W_CARRY_UNMATCHED` | some prior answers matched no rule of this run | list them with their nearest rule; nothing is recorded for them |
| `W_CARRY_TARGET_UNREAD` | the prior run's target could not be read | its judgments are missing; answers still carry |
| `W_CARRY_AFTER_PROPOSE` | answers carried into an already drafted run | `ds2-draft` redrafts the named groups |
| `E_CARRY_SOURCE_CHANGED` | the prior run read different legacy code | no carry; answer from scratch |
| `E_PACKET_NOTE_REQUIRED` | change or skip without a note | ask for the note |
| `E_PACKET_UNKNOWN`, `E_PACKET_VOCAB` | a key or answer ds2 does not know | use the item's key and one of the four answers |
| `E_EXTRACT_PARTIAL` | extraction unfinished | back to `ds2-extract` |
| `E_CONFIG` | the run is not grouped, or a store cannot be read | finish `ds2-extract`; report an unreadable store, never treat it as empty |

## Pause points

- Every answer comes from the operator; ask, never answer on your own reading.
- Carrying a prior run's answers: ask first.

## Hand-off

Next: `ds2-draft` — drafts the openspec proposals with these answers, after reporting
anything still unanswered.
