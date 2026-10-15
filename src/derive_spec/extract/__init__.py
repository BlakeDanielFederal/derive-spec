"""Dispatch for the stdlib/Python extractors (everything Joern does not parse).

``run_all`` walks the source root once and feeds each file to the extractor that claims it; files nobody
claims are ignored. The result is a partial ``Index`` the caller merges with the Joern export.
"""

from __future__ import annotations

from pathlib import Path

from derive_spec.extract import bpmn, jasper, kettle, plsql, properties, spring_xml, thymeleaf
from derive_spec.index import Index

SKIP_DIRS = {".git", ".hg", "node_modules", "target", "build", "dist", ".derive-spec", "e2e", "__pycache__"}


def extract_file(path: Path, rel: str) -> Index | None:
    for extractor in (
        spring_xml.extract,
        properties.extract,
        kettle.extract,
        jasper.extract,
        plsql.extract,
        thymeleaf.extract,
        bpmn.extract,
    ):
        try:
            idx = extractor(path, rel)
        except Exception:
            idx = None
        if idx is not None:
            return idx
    return None


def run_all(
    source_root: Path, include: list[str] | None = None, exclude_dirs: set[str] | None = None
) -> Index:
    skip = SKIP_DIRS | (exclude_dirs or set())
    idx = Index(meta={"extract": "python"})
    for dirpath, dirs, files in __import__("os").walk(source_root):
        dirs[:] = [d for d in dirs if d not in skip]
        for name in files:
            path = Path(dirpath) / name
            if path.suffix.lower() not in {
                ".xml",
                ".properties",
                ".ktr",
                ".kjb",
                ".jrxml",
                ".sql",
                ".html",
                ".bpmn",
            }:
                continue
            rel = path.relative_to(source_root).as_posix()
            if include and not any(rel.startswith(prefix) for prefix in include):
                continue
            part = extract_file(path, rel)
            if part is not None:
                idx.add(part)
    idx._reindex()
    return idx
