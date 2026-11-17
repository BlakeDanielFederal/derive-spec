"""Shared database helpers for the parity adapters (operator-owned).

Legacy  (Rails 7.0, SQLite): DS2_PARITY_LEGACY_DB = path to the .sqlite3 file
        (or a sqlite:///abs/path URL).
Modern  (Spring Boot 3.3, PostgreSQL): DS2_PARITY_MODERN_DB = postgresql:// URL,
        driven through the psql CLI (no Python driver needed).

Both systems use the legacy schema's table and column names, so one table list
serves both sides. Nothing here prints or stores a URL.
"""
import json
import os
import sqlite3
import subprocess

VARS = {"legacy": "DS2_PARITY_LEGACY_DB", "modernized": "DS2_PARITY_MODERN_DB"}

# Child tables first, so plain DELETEs never trip a foreign key.
TABLES = ["articles_tags", "articles_users", "comments", "followers", "articles", "tags", "users"]

# Columns compared on both sides, and the order rows are read in.
COLUMNS = {
    "users": ["id", "username", "email", "password_digest", "image", "bio", "created_at", "updated_at"],
    "articles": ["id", "title", "slug", "description", "body", "user_id", "created_at", "updated_at"],
    "comments": ["id", "body", "article_id", "user_id", "created_at", "updated_at"],
    "tags": ["id", "name", "created_at", "updated_at"],
    "followers": ["id", "follower_id", "following_id"],
    "articles_tags": ["article_id", "tag_id"],
    "articles_users": ["article_id", "user_id"],
}
ORDER = {t: ("id" if "id" in c else ", ".join(c)) for t, c in COLUMNS.items()}


def _target(side):
    name = VARS[side]
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"{name} is not set")
    return value


def _sqlite_path(value):
    return value[len("sqlite:///") - 1:] if value.startswith("sqlite:///") else value


def _psql(url, sql, *flags):
    proc = subprocess.run(
        ["psql", url, "-w", "-X", "-q", "-v", "ON_ERROR_STOP=1", *flags, "-c", sql],
        capture_output=True, text=True, timeout=60,
        env={**os.environ, "PGCONNECT_TIMEOUT": os.environ.get("PGCONNECT_TIMEOUT", "10")},
    )
    if proc.returncode != 0:
        # psql's message can echo connection details; keep only its first line, minus any URL.
        first = (proc.stderr.strip().splitlines() or ["psql failed"])[0]
        raise RuntimeError("psql (modernized database): " + first.split("postgresql://")[0])
    return proc.stdout


def seed_statements(seed_sql):
    """The seed's real statements, or '' when it is still an unfilled template."""
    if not seed_sql or "DS2-PARITY: fill" in seed_sql:
        return ""
    body = "\n".join(l for l in seed_sql.splitlines() if not l.strip().startswith("--")).strip()
    return body


def reset(side, seed_sql):
    target = _target(side)
    seed = seed_statements(seed_sql)
    if side == "legacy":
        con = sqlite3.connect(_sqlite_path(target), timeout=10)
        try:
            for t in TABLES:
                con.execute(f'DELETE FROM "{t}"')
            if con.execute("SELECT 1 FROM sqlite_master WHERE name='sqlite_sequence'").fetchone():
                con.execute("DELETE FROM sqlite_sequence")
            if seed:
                con.executescript(seed)
            con.commit()
        finally:
            con.close()
    else:
        sql = "TRUNCATE TABLE " + ", ".join(TABLES) + " RESTART IDENTITY CASCADE;"
        _psql(target, sql + ("\n" + seed if seed else ""))


def read_all(side):
    target = _target(side)
    state = {}
    if side == "legacy":
        con = sqlite3.connect(_sqlite_path(target), timeout=10)
        con.row_factory = sqlite3.Row
        try:
            for t, cols in COLUMNS.items():
                q = f'SELECT {", ".join(cols)} FROM "{t}" ORDER BY {ORDER[t]}'
                state[t] = [dict(r) for r in con.execute(q).fetchall()]
        finally:
            con.close()
    else:
        parts = []
        for t, cols in COLUMNS.items():
            parts.append(
                f"'{t}', coalesce((SELECT json_agg(r) FROM (SELECT {', '.join(cols)} FROM {t} "
                f"ORDER BY {ORDER[t]}) r), '[]'::json)"
            )
        out = _psql(target, "SELECT json_build_object(" + ", ".join(parts) + ");", "-A", "-t")
        state = json.loads(out.strip())
    return state
