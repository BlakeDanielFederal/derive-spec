<!-- Legacy evidence: what the legacy system does, one entry per behavior.
     Edit an entry only to correct what legacy does (and correct its requirement with it). -->

# Acceptance — <!-- change-id -->

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## <KEY> — <!-- behavior name -->

Given: <!-- the state before -->
When: <!-- the action -->
Then: <!-- the outcome the legacy system produces -->

Edge cases: <!-- semicolon-separated, or none -->
Citation: `<!-- path -->:<!-- start -->-<!-- end -->`
Anchor: <!-- optional: the function, method or class enclosing the cited lines -->
Also cited: <!-- optional: further `path:start-end` ranges, semicolon-separated -->
