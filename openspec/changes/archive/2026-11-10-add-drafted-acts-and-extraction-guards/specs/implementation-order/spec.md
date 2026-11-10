# Spec Delta

## MODIFIED Requirements

### Requirement: Order surfaces where work starts
Each change's acceptance checklist SHALL open with a confirm-deps section naming its
dependencies, marking each one that is not gate-passed as pending, and pointing at
`openspec/INDEX.md` for the order instead of carrying an index position; `parity status`
SHALL name the first implementable change — the first in index order whose dependencies are
all gate-passed and none of whose rules has current legacy evidence `contradicts`.

#### Scenario: Status skips unready dependencies
- **WHEN** `parity status` runs while the bootstrap change is gate-passed and a authored-edge chain behind it is not
- **THEN** the named first implementable change is the first one in index order whose dependencies are all gate-passed

#### Scenario: A frozen checklist does not go stale
- **WHEN** `derive-alpha` was prepared and handed off, and a repaired change `derive-aaa` is later prepared and sorts before it in `INDEX.md`
- **THEN** alpha's acceptance checklist, in the run and in the target, still states its dependencies correctly and names no index position

#### Scenario: Status skips a change legacy contradicts
- **WHEN** the first change in index order has a rule whose current legacy evidence is `contradicts`
- **THEN** the named first implementable change is the next one in index order whose dependencies are all gate-passed
