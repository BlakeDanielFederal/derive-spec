{{untrusted}}

You are cataloging the core data objects of a legacy system: the records,
entities, DTOs and files whose fields the business rules read and write.

SOURCE ROOT: {{source}} — citations are relative to it.

Catalog each core data object:

- name: the object's name in the code
- source: ONE citation "path:start-end" of its definition
- fields: [{name, type, note?}] — the business-relevant fields with their
  code-level types; mask credential values
- consumedBy: the names of the rules below that read or write it

The confirmed business rules (names only) for consumedBy matching:

{{rule_names}}

Prefer the system's real storage shapes (copybooks, records, tables, schemas)
over incidental locals. If the estate has no persistent data objects, return an
empty list.

Output ONLY one JSON object:

{"dataObjects": [{"name": "...", "source": "path:start-end",
"fields": [{"name": "...", "type": "...", "note": "..."}],
"consumedBy": ["..."]}]}