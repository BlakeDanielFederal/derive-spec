# bundle-unknowns Specification

## Purpose
A context bundle states what it does not show, so a drafter never mistakes a partial view of the legacy code for a complete one.

## Requirements

### Requirement: Bundle lists omitted call edges
`derive-spec context build` SHALL record in the bundle every call edge from a shown method that was left out because its confidence is below the bundle threshold, at a call site where no candidate was kept, with the calling method, the call site line, the candidate count and the omitted target. Candidates demoted because wiring selected another candidate at the same call site are resolved, not unknown.

#### Scenario: Dispatch with three candidates
- **WHEN** a shown method calls an interface implemented by three beans and no wiring selects one
- **THEN** the bundle's unknowns list that call site with three candidates, each marked omitted

#### Scenario: Wired dispatch
- **WHEN** wiring selects one candidate and demotes the others below the threshold
- **THEN** the bundle lists no unknown for that call site

### Requirement: Bundle lists methods it does not show in full
The bundle SHALL list, as unknowns, each reachable method that is shown only as a stub, only as trimmed control lines, or not at all because of the depth limit, with its depth and the reason.

#### Scenario: Budget exhausted
- **WHEN** the character budget runs out before a depth-2 method is rendered
- **THEN** that method appears in the unknowns with reason "budget" and its depth

#### Scenario: Depth limit reached
- **WHEN** a method at the maximum depth still has outgoing call edges to methods the bundle does not show
- **THEN** the bundle lists it with reason "depth limit"

#### Scenario: Depth-limit callee already shown
- **WHEN** every callee of a method at the maximum depth is already in the bundle through a shallower route
- **THEN** the method is not listed as a depth-limit unknown

### Requirement: Bundle records path confidence per method
Each method in a bundle SHALL carry its path confidence, the highest value over all paths from the entry point of the lowest edge confidence on the path, and the edges below 1.0 on that best path. A call edge that Spring wiring selected (confidence 0.95 from the linker) SHALL count as confidence 1.0.

#### Scenario: Method reached only through an ambiguous edge
- **WHEN** a method is reachable only through an edge of confidence 0.5
- **THEN** its record shows path confidence 0.5 and lists that edge

#### Scenario: Method reached through certain edges
- **WHEN** every edge on some path to it has confidence 1.0
- **THEN** its record shows path confidence 1.0 and lists no edges

#### Scenario: Method reached through wired dispatch
- **WHEN** a method is reached only through a dispatch call that wiring resolved to it
- **THEN** its record shows path confidence 1.0 and lists no edges

#### Scenario: Shorter ambiguous route and longer certain route
- **WHEN** a method is reachable by a depth-1 edge of confidence 0.5 and by a depth-3 path of only certain edges
- **THEN** its path confidence is 1.0 and its depth is 1

### Requirement: Text view prints unknowns
`derive-spec context show --text` SHALL print an `## unknowns` section after the methods, grouped by reason with counts, listing omitted edges one line per call site, and SHALL print the heading with "none found" when the bundle has no unknowns.

#### Scenario: Bundle with unknowns
- **WHEN** a bundle has two omitted dispatch candidates and one stubbed method
- **THEN** the text view shows both groups with their counts and locations

#### Scenario: Several wide dispatch sites
- **WHEN** a bundle has four call sites that each omit 16 dispatch candidates
- **THEN** the text view lists each call site on one line with its candidate count, so all four sites are shown

#### Scenario: Bundle with no unknowns
- **WHEN** the bundle has none
- **THEN** the section reads "none found" and does not omit the heading

### Requirement: Older bundles are unmeasured
A bundle issued before this capability existed SHALL be reported as "unknowns not measured", never as having no unknowns, by `context show` and by submit.

#### Scenario: Reading a version 2 bundle
- **WHEN** the drafter runs `context show --text` on a version 2 bundle
- **THEN** the unknowns section states that the bundle predates unknown tracking and recommends rebuilding it

#### Scenario: Submitting against a version 2 bundle
- **WHEN** a draft is submitted against that bundle
- **THEN** submit accepts it and records its basis as "unmeasured"
