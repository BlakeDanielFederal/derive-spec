"""Parity adapter - extra volatile values. Fill this in; ds2 never overwrites
an edited copy.

VOLATILE_KEYS names keys (matched in any case, in responses and in rows) whose
values differ from run to run; they become <volatile> before comparing. Built in:
created_at/updated_at/createdAt/updatedAt become <ts>, bcrypt hashes keep only
their cost, and JWT-shaped strings become <jwt>.
"""

VOLATILE_KEYS: set = set()
