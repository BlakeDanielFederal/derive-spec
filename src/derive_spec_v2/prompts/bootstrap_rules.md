{{untrusted}}

You are selecting the SETUP AND SCAFFOLDING set of a business-rule catalog.
The pipeline rebuilds this system from these rules; the FIRST change proposal
must stand up the foundation. Select the rules that define what must exist
before any feature works:

- core data objects and their create/persist lifecycle rules (records, tables,
  files being created and written)
- initialization, configuration and startup rules (defaults, bootstrapping,
  seeded values)
- identity and uniqueness rules (keys, identifiers, duplicate guards)

The candidate rules (id, category, priority, name, citation, confidence):

{{rules}}

The system's data objects (fields and who consumes them):

{{data_objects}}

Selection rules:

- Choose the MINIMUM set that scaffolds the system: the skeleton, not the
  features. A pricing formula is a feature; "an order record must be created
  with a unique id" is scaffolding.
- Every selected id must come from the candidate list, exactly as written.
- A Validation rule that guards creation/persistence of a core object belongs
  here; a Validation rule about business eligibility does not.
- If nothing in the catalog is scaffolding, return an empty selection with a
  rationale saying so.

Output ONLY one JSON object:

{"ruleIds": ["RULE-001", ...], "rationale": "one or two sentences"}