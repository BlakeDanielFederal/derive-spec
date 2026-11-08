"""Shard a source tree into extraction units for per-module rule mining.

Vendored and adapted from Anthropic's code-modernization plugin
``scripts/make_shards.py`` (Apache-2.0 — see NOTICE). Adaptations for derive-spec
v2: the source is any directory (not ``legacy/<system>``); results are returned
to the caller which writes them under the output workspace; a topology map is
optional (``topology.json``); shard names are sanitized before they become
journal labels and prompt text. Standard library only.
"""

from __future__ import annotations

import fnmatch
import os
import re
import sys
from dataclasses import dataclass, field
from typing import Any

SOURCE_EXT = {
    # mainframe and legacy business languages
    ".cbl",
    ".cob",
    ".cobol",
    ".cpy",
    ".pli",
    ".pl1",
    ".jcl",
    ".proc",
    ".rpg",
    ".rpgle",
    ".sqlrpgle",
    ".clle",
    ".nat",
    ".ada",
    ".adb",
    ".ads",
    ".asm",
    ".bms",
    ".map",
    ".pas",
    ".dpr",
    ".prg",
    ".f",
    ".for",
    ".f90",
    ".f77",
    # general purpose
    ".java",
    ".kt",
    ".scala",
    ".groovy",
    ".cs",
    ".vb",
    ".vbs",
    ".bas",
    ".cls",
    ".frm",
    ".fs",
    ".c",
    ".h",
    ".cc",
    ".cpp",
    ".cxx",
    ".hpp",
    ".m",
    ".mm",
    ".go",
    ".rs",
    ".py",
    ".rb",
    ".php",
    ".pl",
    ".pm",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".swift",
    ".lua",
    ".tcl",
    ".erl",
    ".ex",
    ".exs",
    ".clj",
    ".hs",
    ".ml",
    ".r",
    ".sh",
    ".bat",
    ".ps1",
    # web and data
    ".asp",
    ".aspx",
    ".ascx",
    ".cshtml",
    ".jsp",
    ".jspx",
    ".sql",
    ".pks",
    ".pkb",
    ".plsql",
    ".tf",
}
SKIP_DIRS = {
    ".git",
    ".svn",
    ".hg",
    "node_modules",
    "vendor",
    "third_party",
    "thirdparty",
    "dist",
    "build",
    "target",
    "bin",
    "obj",
    "out",
    "__pycache__",
    ".venv",
    "venv",
    ".tox",
    ".gradle",
    ".idea",
    "coverage",
    "fixtures",
    "testdata",
    "test-data",
    "generated",
}
TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs"}
MAX_FILES = 25
MAX_LOC = 5000
SMALL = 300
TINY_ESTATE = 30
MAX_BYTES = 5_000_000

_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")


@dataclass
class Shard:
    name: str
    domain: str
    files: list[str] = field(default_factory=list)  # repo-relative, POSIX separators
    loc: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "domain": self.domain, "files": self.files, "loc": self.loc}


@dataclass
class ShardResult:
    shards: list[Shard]
    origin: str
    notes: list[str] = field(default_factory=list)
    tiny_estate: bool = False
    total_files: int = 0
    pattern: str = ""


def safe_label(name: str) -> str:
    """A shard name before it becomes a label or prompt text: strip control
    characters, shell expansion, glob characters and quoting."""
    name = _CONTROL_RE.sub("", name)
    for dangerous, replacement in (
        # existing single quotes are removed first, so backticks and double
        # quotes can safely become single quotes
        ("'", ""),
        ('"', "'"),
        ("`", "'"),
        ("$", ""),
        ("*", ""),
        ("?", ""),
        ("[", "("),
        ("]", ")"),
        (";", "-"),
        ("&", "-"),
        ("|", "-"),
        ("<", "("),
        (">", ")"),
    ):
        name = name.replace(dangerous, replacement)
    return name.strip() or "unnamed"


def safe_file(rel: str, source: os.PathLike[str] | str) -> str | None:
    """A shard file must be relative, contain no ``..`` and no control character,
    and resolve inside the source directory — or it is dropped. Absolute paths
    are rejected, never rewritten: only ``_relative_to_source`` legitimately
    handles absolutes. (A newline in a file name would otherwise become a free
    line of the extractor prompt's file list, D4.)"""
    rel = rel.replace("\\", "/")
    if not rel or rel.startswith("/") or os.path.isabs(rel) or _CONTROL_RE.search(rel):
        return None
    if ".." in rel.split("/"):
        return None
    if not contained(str(source), rel):
        return None
    return rel


def too_broad(path: str) -> bool:
    """The filesystem root, the home directory or one of its parents: never a
    system's code."""
    real = os.path.realpath(path)
    home = os.path.realpath(os.path.expanduser("~"))
    parts = [p for p in real.split(os.sep) if p]
    return real == os.sep or len(parts) < 2 or home == real or home.startswith(real + os.sep)


def count_lines(path: str) -> int | None:
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return None
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        return None
    if b"\x00" in data[:4096]:
        return None
    return data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)


def matcher(pattern: str):
    """A glob matches a name or a path (or its file name); a plain name also
    matches what lies beneath it."""
    plain_name = not any(ch in pattern for ch in "*?[")
    wanted = pattern.strip("/")

    def match(text: str) -> bool:
        if fnmatch.fnmatch(text, pattern) or fnmatch.fnmatch(os.path.basename(text), pattern):
            return True
        if plain_name:
            padded = "/" + text.strip("/") + "/"
            return padded.startswith("/" + wanted + "/") or ("/" + wanted + "/") in padded
        return False

    return match


def contained(source: str, rel: str) -> bool:
    """True when ``rel`` under the source directory really resolves inside it
    (no ``..``, no symlink out)."""
    root = os.path.realpath(source)
    real = os.path.realpath(os.path.join(source, rel))
    return real == root or real.startswith(root + os.sep)


def _relative_to_source(path: str, source: str) -> str | None:
    """A topology ``file`` may be absolute, output-relative or source-relative:
    return it source-relative, or None when it lives outside the source."""
    path = path.replace("\\", "/")
    if os.path.isabs(path):
        rel = os.path.relpath(path, source).replace(os.sep, "/")
        return None if rel.startswith("..") else rel
    source_norm = os.path.normpath(source).replace(os.sep, "/").rstrip("/") + "/"
    if path.startswith(source_norm):
        return path[len(source_norm) :]
    return path


def _shared_locations(modules: list[dict[str, Any]], source: str) -> list[str]:
    seen: dict[str, list[str]] = {}
    for module in modules:
        for rel in module["files"]:
            seen.setdefault(rel, []).append(str(module.get("name")))
    return [
        rel for rel, owners in seen.items() if len(owners) > 1 or os.path.isdir(os.path.join(source, rel))
    ]


def from_topology(topology: dict[str, Any], source: str, pattern: str) -> tuple[list[Shard], int, list[str]]:
    """One shard per map module; small modules of the same domain are merged —
    never split. Raises ValueError when the map cannot be sharded by module."""
    modules: list[dict[str, Any]] = []
    names: set[str] = set()
    escaped: list[str] = []

    def walk(node: dict[str, Any], domain: str) -> None:
        kind = node.get("kind")
        if kind == "domain":
            domain = str(node.get("name") or node.get("id", ""))
        if kind == "module" and node.get("file"):
            rel = _relative_to_source(str(node["file"]), source)
            if rel and not contained(source, rel):
                escaped.append(rel)
            elif rel:
                name = str(node.get("name") or node.get("id"))
                if name in names:
                    name = str(node.get("id") or name)  # names repeat across domains; ids are unique
                names.add(name)
                modules.append(
                    {"name": name, "domain": domain, "files": [rel], "loc": node.get("loc") or None}
                )
        for child in node.get("children", []):
            walk(child, domain)

    walk(topology["root"], "")
    total = len(modules)
    shared = _shared_locations(modules, source)
    if shared:
        raise ValueError(
            f"{len(shared)} map module(s) share a location or name a directory instead "
            f"of a file (first: {shared[0]})"
        )
    if pattern:
        match = matcher(pattern)
        modules = [m for m in modules if match(str(m["name"])) or any(match(f) for f in m["files"])]
    shards: list[Shard] = []
    pool: dict[str, Shard] = {}
    counter: dict[str, int] = {}
    for module in modules:  # merge small modules of the same domain; never split one
        loc = module["loc"] or 0
        if module["loc"] and loc < SMALL:
            current = pool.get(module["domain"])
            if current is None or (current.loc or 0) >= SMALL or len(current.files) >= MAX_FILES:
                counter[module["domain"]] = counter.get(module["domain"], 0) + 1
                current = Shard(
                    name=f"{module['domain'] or 'misc'}:small-{counter[module['domain']]}",
                    domain=module["domain"],
                )
                pool[module["domain"]] = current
                shards.append(current)
            current.files += module["files"]
            current.loc = (current.loc or 0) + loc
        else:
            shards.append(
                Shard(
                    name=str(module["name"]),
                    domain=str(module["domain"]),
                    files=list(module["files"]),
                    loc=loc,
                )
            )
    return shards, total, escaped


def from_tree(source: str, pattern: str, include_all: bool) -> tuple[list[Shard], int, dict[str, int]]:
    by_dir: dict[str, list[tuple[str, int | None]]] = {}
    skipped = {"vendored or generated": 0, "tests": 0, "unreadable or binary": 0, "symbolic links": 0}
    for root, dirs, files in os.walk(source):
        kept: list[str] = []
        for directory in sorted(dirs):
            if directory in SKIP_DIRS or (directory.startswith(".") and directory not in (".",)):
                skipped["vendored or generated"] += 1
            elif directory.lower() in TEST_DIRS and not include_all:
                skipped["tests"] += 1
            else:
                kept.append(directory)
        dirs[:] = kept
        for name in sorted(files):
            if os.path.splitext(name)[1].lower() not in SOURCE_EXT or name.endswith(".min.js"):
                continue
            path = os.path.join(root, name)
            if os.path.islink(path):
                skipped["symbolic links"] += 1  # a link can point outside the source directory
                continue
            lines = count_lines(path)
            if lines is None:
                skipped["unreadable or binary"] += 1
                continue
            rel = os.path.relpath(path, source).replace(os.sep, "/")
            by_dir.setdefault(os.path.dirname(rel), []).append((rel, lines))
    if pattern:
        match = matcher(pattern)
        by_dir = {d: [f for f in fs if match(f[0])] for d, fs in by_dir.items()}
    shards: list[Shard] = []
    total = 0
    for directory in sorted(by_dir):
        entries = by_dir[directory]
        total += len(entries)
        chunk: list[str] = []
        chunk_loc = 0
        part = 1
        label = directory or "."
        for rel, lines in [*entries, (None, 0)]:
            if rel is None or (chunk and (len(chunk) >= MAX_FILES or chunk_loc + (lines or 0) > MAX_LOC)):
                if chunk:
                    shards.append(
                        Shard(
                            name=label if part == 1 else f"{label}#{part}",
                            domain=directory,
                            files=chunk,
                            loc=chunk_loc or None,
                        )
                    )
                    part += 1
                chunk, chunk_loc = [], 0
            if rel is not None:
                chunk.append(rel)
                chunk_loc += lines or 0
    return shards, total, skipped


def build_shards(
    source: str,
    *,
    pattern: str = "",
    include_all: bool = False,
    topology: dict[str, Any] | None = None,
) -> ShardResult:
    """The sharding entry point. Returns shards + notes; 0 shards is the
    caller's ``E_NO_SHARDS`` finding, never an exception here."""
    notes: list[str] = []
    if too_broad(source):
        raise ValueError(
            f"{source} is too broad to be one system (the filesystem root, your home directory or a "
            "top-level directory). Point at the directory that holds the code."
        )
    if not os.path.isdir(source):
        raise ValueError(f"no code at {source}: the source directory does not exist")

    shards: list[Shard] = []
    total_files = 0
    origin = ""
    if topology is not None:
        try:
            shards, modules, escaped = from_topology(topology, source, pattern)
            origin = f"{modules} map modules"
            if escaped:
                notes.append(
                    f"{len(escaped)} map file(s) resolve outside the source directory and were left out "
                    f"(first: {escaped[0]})"
                )
            missing = [f for s in shards for f in s.files if not os.path.exists(os.path.join(source, f))]
            if missing:
                notes.append(
                    f"{len(missing)} file(s) named by the map do not exist under the source directory "
                    f"(first: {missing[0]})"
                )
        except (ValueError, KeyError) as error:
            notes.append(f"the map cannot be sharded by module ({error}); reading the directory tree instead")
            shards, total_files, skipped = from_tree(source, pattern, include_all)
            origin = f"{total_files} source files (tree)"
    else:
        shards, total_files, skipped = from_tree(source, pattern, include_all)
        origin = f"{total_files} source files (no topology: read from the directory tree)"
        left_out = ", ".join(f"{n} {k}" for k, n in skipped.items() if n)
        if left_out:
            notes.append(f"left out: {left_out}")

    # sanitize names/paths before anything downstream uses them
    clean: list[Shard] = []
    for shard in shards:
        files = [f for f in (safe_file(f, source) for f in shard.files) if f]
        dropped = len(shard.files) - len(files)
        if dropped:
            notes.append(f"shard {shard.name}: {dropped} unsafe file path(s) dropped")
        if files:
            clean.append(
                Shard(
                    name=safe_label(shard.name), domain=safe_label(shard.domain), files=files, loc=shard.loc
                )
            )
    shards = clean

    file_count = total_files or sum(len(s.files) for s in shards)
    tiny_estate = topology is None and 0 < file_count < TINY_ESTATE
    if tiny_estate:
        notes.append(
            f"tiny estate: fewer than {TINY_ESTATE} source files, so sharding adds little "
            "(lens mode is the right extraction mode)"
        )
    return ShardResult(
        shards=shards,
        origin=origin,
        notes=notes,
        tiny_estate=tiny_estate,
        total_files=file_count,
        pattern=pattern,
    )


def main(argv: list[str] | None = None) -> int:
    """CLI form for debugging: make_shards.py <source> [pattern] [--all]."""
    argv = list(sys.argv[1:] if argv is None else argv)
    args = [a for a in argv if not a.startswith("--")]
    include_all = "--all" in argv
    if not args:
        print("usage: shards.py <source> [module-pattern] [--all]", file=sys.stderr)
        return 2
    source, pattern = args[0], (args[1] if len(args) > 1 else "")
    try:
        result = build_shards(source, pattern=pattern, include_all=include_all)
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 1
    loc = sum(s.loc or 0 for s in result.shards)
    print(f"{len(result.shards)} shards from {result.origin}, {result.total_files} files, {loc} lines")
    for shard in result.shards:
        print(f"  {shard.name} ({len(shard.files)} files)")
    for note in result.notes:
        print(f"note: {note}")
    return 0 if result.shards else 1


if __name__ == "__main__":
    sys.exit(main())
