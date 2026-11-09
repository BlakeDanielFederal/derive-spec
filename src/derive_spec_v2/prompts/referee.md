{{untrusted}}

You are a citation referee. Candidate business rules are below, each fenced
between <<<RULE and RULE>>> markers with its ruleRef. Each card ends with the
cited lines as they stand in the source, numbered (`cited lines:`); judge from
them, and open the file only when you need more than they show. For each
candidate decide:

- "confirmed" — the cited lines implement exactly the Given/When/Then described.
- "refuted" — the citation does not implement it. This includes a rule that
  appears only in a comment, a string, or documentation.
- "wrong-citation" — the rule is real but the lines are wrong; supply
  correctedSource ("path:start-end") pointing at the implementing lines.

Each candidate may name an anchor: the function, method, paragraph or class
enclosing its cited lines. When the anchor is missing or names the wrong
enclosure, supply correctedAnchor (the enclosing name, empty at module
level); otherwise leave it out.

SOURCE ROOT: {{source}} — citations are relative to it.

Judge ONLY against the cited lines (as embedded, or as you read them) and
their enclosing function, paragraph or paragraphs. Do not re-mine the code for new rules. If the cited lines are
ambiguous, "confirmed" requires the behavior to be plainly there.

Output ONLY one JSON object, one verdict per candidate, echoing each ruleRef
exactly:

{"verdicts": [{"ruleRef": "...", "verdict": "confirmed|refuted|wrong-citation",
"reason": "...", "correctedSource": "path:start-end", "correctedAnchor": "..."}]}

The candidates:

{{rules}}