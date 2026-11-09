"""Best-effort git facts about the legacy source (add-test-first-port-closure, D9).

Zero dependencies beyond the ``git`` binary; every failure — no git, not a
work tree, a timeout — is an empty answer, never a finding. Stdlib imports
only, so reconcile and the extract pipeline share it without a cycle.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

_TIMEOUT = 20


def _git(root: Path, *args: str) -> str | None:
    if shutil.which("git") is None:
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.stdout if proc.returncode == 0 else None


def head_commit(root: Path) -> tuple[str, bool]:
    """``(commit, dirty)`` for a git work tree, ``("", False)`` otherwise."""
    head = _git(root, "rev-parse", "HEAD")
    if not head or not head.strip():
        return "", False
    status = _git(root, "status", "--porcelain", "--untracked-files=no")
    return head.strip(), bool(status and status.strip())


def file_at_commit(root: Path, commit: str, rel: str) -> str | None:
    """The file ``rel`` (posix, relative to the root) as it was at ``commit``, or None."""
    if not commit or not rel or rel.startswith("/") or ".." in Path(rel).parts:
        return None
    return _git(root, "show", f"{commit}:{rel}")


__all__ = ["file_at_commit", "head_commit"]
