{{untrusted}}

You draft the ACT of confirmed business rules: the HTTP requests that make the
legacy system show each rule's behavior. Each rule is below, fenced between
<<<RULE and RULE>>> markers with its ruleRef, and ends with its cited lines as
they stand in the source, numbered (`cited lines:`). Read the routes, request
shapes and serializers you need under the source root; do not mine new rules.

SOURCE ROOT: {{source}} — citations are relative to it.

For each rule return one act, as data:

- "steps": 1 to 12 requests, in order. Each has "id" (letters, digits,
  underscores; unique in the act), "method", "path", optionally "json" (a JSON
  body) or "body" (a text body), "headers", "capture", and "compare".
  - "path" is RELATIVE to the system's base URL: it starts with "/" and never
    holds a scheme or a host.
  - "capture" names values taken from that step's response, for later steps:
    {"token": "body.user.token"}. A location is "status", "body.<dotted path>"
    (list items as [0]), or "headers.<name>".
  - A later step uses a captured value as {{reference}} in its path, a header value,
    or any string inside its JSON body.
  - "compare": true marks a response the rule is about. Setup steps (registering
    a user, creating a record) leave it out. At least one step is compared.
- The act must be self-contained: it creates what it needs through the system's
  own API, with values that name the rule (a user "r018", not "test"), so acts
  never collide. The same steps run unchanged on the rebuilt system.
- "expect": up to 8 checks that restate the rule's THEN over the act's own
  outcome. Each is {"at": <location>, "op": <operator>, "value": <value>} with
  "at" = "<step id>.status", "<step id>.body.<path>", "<step id>.headers.<name>"
  or "state.<path>", and "op" one of "equals", "in" (value is a list),
  "exists", "absent", "contains". Check what the rule promises (a status, a
  field, a refusal), not incidental wording.
- "params" and "cases" (optional): when the rule has a condition with a
  boundary, or the card lists edge cases, declare the varied values as
  "params" (name to default value), use them as {{reference}} in the steps, and
  add up to 6 "cases": {"id", "why", "params": {name: value}, "expect": [...]}.
  Give one case on each side of every boundary and one per edge case. A JSON
  value that is exactly "{{reference}}" takes the parameter's JSON type.
- "mutation": ONE exact text replacement on ONE of the rule's cited lines that
  reverses or removes the rule's condition: {"file": <path relative to the
  source root>, "line": <line number>, "before": <text that occurs exactly once
  on that line>, "after": <its replacement>}. When the cited lines hold no
  condition to mutate, leave it out and say why in "noMutationReason".
- "hand": when the rule's behavior cannot be triggered by HTTP requests alone
  (it needs a forged token, a direct database row, a clock, a batch job), return
  no steps and say why in one line in "hand".

Output ONLY one JSON object, one act per rule, echoing each ruleRef exactly:

{"acts": [{"ruleRef": "...", "steps": [{"id": "...", "method": "POST",
"path": "/...", "json": {}, "capture": {}, "compare": true}], "expect":
[{"at": "...", "op": "equals", "value": 0}], "params": {}, "cases": [],
"mutation": {"file": "...", "line": 0, "before": "...", "after": "..."},
"noMutationReason": "", "hand": ""}]}

The rules:

{{rules}}
