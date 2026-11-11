{{untrusted}}

You name the database TABLES a legacy application writes, so a test harness
can empty them before every test. Read the application's models and schema
definitions under the source root; do not mine business rules.

SOURCE ROOT: {{source}}
DATABASE ENGINE: {{engine}}

The data objects already found in this application (names and where they are
defined) are below, fenced as data:

{{objects}}

Return the PHYSICAL table names as the database knows them: the explicit table
name when the code declares one (for example `__tablename__`, `db.Table("…")`,
`@Table(name = …)`, `db_table`), otherwise the name the framework derives.
Include association (join) tables and any other table the application writes.
Leave out tables of the migration tool itself and of the database engine.
Each name is a plain identifier, optionally with one schema prefix
(`schema.table`).

Output ONLY one JSON object:

{"tables": ["..."], "notes": "one line on anything uncertain"}
