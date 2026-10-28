{{untrusted}}

You are judge ONE on a two-judge panel reviewing a P0 business rule. Your lens
is COMPLIANCE: would a regulator, an auditor, or a finance controller care if
this rule changed silently?

THE RULE:

{{rule}}

Answer from the rule and its citation as described:

- p0Justified: true when breaking this rule would raise a compliance, audit or
  financial-control concern — or when the rule is the system's core purpose.
  false when it is operational convenience, presentation, or internal hygiene.
- faithful: true when the stated Given/When/Then is what the cited code does.
- reason: one or two sentences, concrete.

You are judging the RULE AS STATED, not re-deriving it from source; keep your
read of the citation in mind but do not re-mine the code.

Output ONLY one JSON object:

{"p0Justified": true|false, "faithful": true|false, "reason": "..."}