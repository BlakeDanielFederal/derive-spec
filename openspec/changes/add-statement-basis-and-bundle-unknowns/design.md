# Design

## Context

See proposal.md for motivation. Current behavior this change builds on:

- `context.build` walks `calls` edges through `_callee_ids`, which keeps only edges with confidence of at least 0.5. `add_call_edges` gives each of n dispatch candidates confidence 1/n, and the linker later raises the wired candidate and lowers the rest. Edges for three or more unwired candidates are therefore omitted from the walk with no record.
- Only Java methods are shown (`lang == "java"`). Reachability stops at `MAX_DEPTH` (6), and methods past the character budget become stubs.
- Call sites with no internal callee produce no edge at all, so calls into libraries and into code the index could not resolve are invisible to the bundle.
- `submit` collects verifier warnings and returns them with acceptance, including on dry runs. The ledger entry already holds per-statement judge, quality and review data that is cleared on `revise:` (`store.upsert_statement`).
- The SpecStatements schema is treated as immutable. Draft-only fields live in `draft-submission.schema.json`.
- `render/traceability.build` receives only the statements document, not the ledger.

## Goals / Non-Goals

**Goals:**
- Make what a bundle leaves out visible to the drafter, the verifier and reviewers, using only data the index already has.
- Compute a statement's basis mechanically so it cannot be self-reported.
- Keep every existing workspace, bundle and installed skill working.

**Non-Goals:**
- Reporting calls the index never resolved (library and unresolved sites). See Open Questions.
- Changing edge confidences, the linker or Joern export.
- Gating render or `proposal check` on basis.
- Changing the SpecStatements schema or the rendered `spec.md` text.

## Decisions

**1. Record unknowns in the bundle at build time, not recompute them later.**
`build` already iterates the edges; it gains one pass that emits `unknowns` records of the form `{kind, at, detail}` with kinds `omitted_edge`, `stubbed_method` (stubbed, trimmed or past budget) and `depth_limit`. Submit then reads the bundle it was issued, so the verifier and drafter see the same list. Alternative: derive at submit from the index. Rejected because the index can change between build and submit, and `E_BUNDLE_STALE` exists precisely so a bundle is a fixed contract.

**2. Path confidence is recorded per method and computed from the best path.**
`reachable_methods` returns shallowest depth only. It is extended to also compute, per method, the path confidence: the maximum over all paths from the entry (within `MAX_DEPTH`) of the minimum edge confidence on the path, so a method reachable through one certain route is `1.0` even if a shorter route is ambiguous. This is a bottleneck-path search, done as a label-correcting pass over the same bounded graph. Depth stays the shallowest depth, unchanged. Each method also records `inferred_via`: the edges below 1.0 on its best path (empty when the confidence is 1.0). That is what basis lists as reasons, and it keeps the bundle small compared with storing whole paths.
A call edge Spring wiring selected (the linker's `WIRED_CONFIDENCE`, 0.95) counts as 1.0 here: wiring settled the dispatch, so a statement resting on it is `direct`, not `inferred`. Likewise, unknowns list omitted edges only at call sites where no candidate was kept, so the 0.05 candidates demoted by wiring are not unknowns. Decided after group 1 showed every wired call would otherwise mark its statements `inferred`.
Alternatives: minimum along the shallowest path only (simpler, but reports `inferred` for methods that also have a certain route); recording both values. Chosen after weighing false `inferred` labels against a slightly heavier search.

**3. Basis lives on the ledger entry, not in the statements document.**
Same place as `judge`, `quality` and `review`, popped on revise, and untouched by the immutable schema. Alternative: add `basis` to SpecStatements. Rejected because it breaks every installed skill and sidecar reader, and a computed value should not sit in the drafter-writable document.

Values are `direct`, `inferred` and `unmeasured`. `unmeasured` covers version 2 bundles and entries predating this change; it is distinct from `direct` so absence of data is never read as a clean result.

**4. Sidecar and proposal facts take the ledger entry as input.**
`traceability.build` and `proposal.facts` gain the ledger entry as an extra argument; callers in `render` already hold the ledger. Missing basis becomes `unmeasured`.

**5. Absence is declared with a draft-only boolean plus a wording check.**
`absence` goes in the draft schema only. The check cannot read intent, so `W_ABSENCE_UNDECLARED` uses a narrow, case-sensitive match on "SHALL NOT" and "MUST NOT" (the forms the verifier already requires for normative wording). Alternative: infer absence from any negation. Rejected as noisy. Both findings are warnings, in line with `W_IMPL_DETAIL`: the drafter is told, a reviewer decides.

**6. Reachability for `W_ABSENCE_UNPROVEN` is limited to unknowns whose `at` method is a cited method or a descendant of one in the bundle's call tree.**
An absence claim ("never sends the email") depends on what the cited method goes on to call, so omitted edges below it are the ones that can hide the behavior. Ancestors are not considered: they decide whether the cited method is reached, not what it does. Listing every unknown in the bundle would make the warning fire on nearly every statement. Alternatives: warn on any unknown (rejected for that reason), or include ancestors (rejected as noise for the same reason, with no bearing on the claim).

**7. Review ordering uses basis as a tiebreak, not a new rank.**
`rank` keeps its meaning; the sort key becomes `(rank, not inferred, id)`: inferred statements come first within a rank, and unmeasured and direct statements stay in id order. This avoids renumbering ranks that tests and reviewers rely on. The pilot measurement showed why `unmeasured` must not rank above `direct`: in a ledger of mostly unmeasured entries, re-drafting a statement made it `direct` and sent it from position 94 to the bottom of a 219-item queue, although its open problem (a missing gap) is one basis cannot see.

**8. Basis is not rendered into `spec.md`.**
Reviewers of the OpenSpec change would see which requirements rest on inferred dispatch, but the signal is unproven: if `inferred` is often a false alarm (see Risks), notes in front of PMs would erode trust in the specs. The sidecar, `review list`, `proposal facts` and `metrics` carry it for now. Revisit after the pilot run (task 5.2): if the false-`inferred` rate is low, add a plain-language blockquote like the existing pending-decision notes, outside the 500-character requirement text, or per-theme counts in `proposal.md`. Alternative: render the note now. Rejected until the rate is measured.

**Compatibility and stale state.**
- Bundle `version` becomes 3. Readers treat a missing `unknowns` key as "not measured" and render a notice. A v2 bundle still submits; the ledger records `unmeasured`.
- `E_BUNDLE_STALE` is unchanged: a rebuilt index still invalidates bundles by `cpg_id`, so basis is never computed against edges that have since changed.
- `derive-spec refresh` re-anchors evidence but does not rebuild bundles. Statements keep the basis from the bundle they were drafted against. A later rebuild plus `revise:` recomputes it. Refresh does not recompute basis.
- Installed skills in target repos stay valid because `absence` is optional. They simply never set it, so the wording check is what catches them.

## Risks / Trade-offs

- [Warning fatigue if unknowns are listed for every call into utility code] → Only edges between indexed methods are reported, and basis reasons use cited methods only. Measure on the pilot workspace before release (see tasks).
- [Bundle size grows, against the 12k tokens per statement target] → Text view groups and counts, listing individual items only for the first 10 per group, with a pointer to the JSON. Omitted edges are listed one line per call site (first 5 candidate names), so one wide dispatch cannot hide the other sites. Measured on the pilot: about 38 tokens per statement on average, 157 on the worst entry.
- [Wording check misses negation phrased as "SHALL ensure that no ..."] → Accepted; the flag is advisory and the skill tells drafters to set it for any claim that something never happens.
- [Basis `inferred` may be read as "wrong"] → Docs and review output describe it as "rests on an inferred call edge", not a quality verdict.
- [Unwired ties at exactly 0.5 still enter the walk as today] → Out of scope; they carry path confidence 0.5 and so surface as `inferred` unless another path is certain.
- [Best-path search costs more than a plain breadth-first pass on very large fan-outs, such as the 1,647-method reachability case] → The search is bounded by `MAX_DEPTH`; time bundle builds on that entry point in task 5.2 and fall back to the shallowest-path rule if it is slow.
- [Best path can hide uncertainty on a shallower route the code might actually take] → Basis says only that the method has a certain route in the call graph, not that it is the one taken; the unknowns list still shows the omitted alternatives.

## Open Questions

- Should call sites with no internal callee be reported as their own unknown kind? The index counts 3,875 such sites on the pilot repo (5.2%), but most are JDK or library calls, so a naive list is noise. Deferring does not change the specs: a new kind can be added to `unknowns` later without a schema change.
- Should `proposal check` eventually warn when a theme is built mostly from `inferred` statements? Deferred until pilot data shows whether basis tracks review outcomes.
