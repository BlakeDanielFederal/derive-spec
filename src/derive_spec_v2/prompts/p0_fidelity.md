{{untrusted}}

You are judge TWO on a two-judge panel reviewing a P0 business rule. Your lens
is FIDELITY: re-derive the behavior from the cited code, independently, then
say whether the rule states it correctly.

SOURCE ROOT: {{source}}

THE RULE:

{{rule}}

The card ends with the cited lines as they stand in the source, numbered
(`cited lines:`). Re-derive what the code does from them; open the file
(paths are relative to the source root) only when you need more than they
show. Then:

- faithful: true when the rule's Given/When/Then matches your re-derivation —
  including parameters and edge cases. false when it differs in any
  behavior-relevant way.
- p0Justified: true when the behavior is the system's core purpose or breaking
  it is costly/irreversible; false otherwise.
- reason: the discrepancy or the confirmation, concretely.

Output ONLY one JSON object:

{"p0Justified": true|false, "faithful": true|false, "reason": "..."}