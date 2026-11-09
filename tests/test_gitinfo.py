"""The legacy commit: recorded once at run start, written to run.json, a citation fallback (D9)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from derive_spec_v2 import gitinfo
from derive_spec_v2.cli import app
from derive_spec_v2.extract.pipeline import snapshot_source
from derive_spec_v2.reconcile import resolve_ranges, unresolved_ranges

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        check=True,
        env={
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@x",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@x",
            "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
            "HOME": str(root),
        },
    ).stdout


def _repo(tmp_path: Path) -> Path:
    root = tmp_path / "legacy"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "views.py").write_text("".join(f"line {n}\n" for n in range(1, 81)), encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "legacy")
    return root


@needs_git
def test_head_commit_and_dirty(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    commit, dirty = gitinfo.head_commit(root)
    assert len(commit) == 40 and dirty is False
    (root / "pkg" / "views.py").write_text("changed\n", encoding="utf-8")
    assert gitinfo.head_commit(root) == (commit, True)
    (root / "new.py").write_text("x\n", encoding="utf-8")  # untracked files are not "dirty"
    assert gitinfo.head_commit(root)[1] is True  # still dirty from views.py


def test_a_plain_directory_has_no_commit(tmp_path: Path) -> None:
    (tmp_path / "plain" / "a.py").parent.mkdir()
    (tmp_path / "plain" / "a.py").write_text("x\n", encoding="utf-8")
    assert gitinfo.head_commit(tmp_path / "plain") == ("", False)
    snap = snapshot_source(tmp_path / "plain")
    assert snap.commit == "" and snap.dirty is False


def test_no_git_binary_is_an_empty_answer(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(gitinfo.shutil, "which", lambda name: None)
    assert gitinfo.head_commit(tmp_path) == ("", False)
    assert gitinfo.file_at_commit(tmp_path, "abc", "a.py") is None


@needs_git
def test_the_snapshot_records_the_commit_once(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from test_e2e_stub import make_full_stub

    root = _repo(tmp_path)
    (root / "pkg" / "views.py").write_text("".join(f"line {n}\n" for n in range(1, 81)) + "# edit\n", "utf-8")
    first, _ = gitinfo.head_commit(root)
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: make_full_stub())
    out = tmp_path / "out"
    result = CliRunner().invoke(app, ["extract", str(root), "--output", str(out), "-r", "claude", "--json"])
    assert result.exit_code == 0, result.output
    state = json.loads((out / ".derive-spec" / "state.json").read_text(encoding="utf-8"))
    assert state["sourceSnapshot"]["commit"] == first and state["sourceSnapshot"]["dirty"] is True
    _git(root, "commit", "-qam", "later")
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: make_full_stub())
    again = CliRunner().invoke(app, ["extract", str(root), "--output", str(out), "--resume", "--json"])
    assert again.exit_code == 0, again.output
    state = json.loads((out / ".derive-spec" / "state.json").read_text(encoding="utf-8"))
    assert state["sourceSnapshot"]["commit"] == first and state["sourceSnapshot"]["dirty"] is True


@needs_git
def test_a_moved_file_resolves_at_the_recorded_commit(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    commit, _ = gitinfo.head_commit(root)
    (root / "pkg" / "views.py").rename(root / "pkg" / "handlers.py")
    assert unresolved_ranges("`pkg/views.py:40-52`", root) == ["pkg/views.py:40-52"]  # tree only
    assert resolve_ranges("`pkg/views.py:40-52`", root, commit=commit) == ([], "commit")
    assert resolve_ranges("`pkg/handlers.py:40-52`", root, commit=commit) == ([], "tree")
    # past the end at both the tree and the commit: still unresolved
    assert resolve_ranges("`pkg/views.py:70-900`", root, commit=commit) == (["pkg/views.py:70-900"], "")
    # no commit recorded: the tree alone decides
    assert resolve_ranges("`pkg/views.py:40-52`", root, commit="") == (["pkg/views.py:40-52"], "")
    assert gitinfo.file_at_commit(root, commit, "../etc/passwd") is None


@needs_git
def test_handoff_check_falls_back_to_the_commit(tmp_path: Path, fake) -> None:  # type: ignore[no-untyped-def]
    from test_reconcile import acceptance_file, edit, handed_off

    run, target = handed_off(tmp_path)
    legacy = tmp_path / "legacy-src"
    _git(legacy, "init", "-q")
    _git(legacy, "add", ".")
    _git(legacy, "commit", "-q", "-m", "legacy")
    commit, _ = gitinfo.head_commit(legacy)
    state_file = run / ".derive-spec" / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8"))
    state.setdefault("sourceSnapshot", {})["commit"] = commit
    state_file.write_text(json.dumps(state), encoding="utf-8")
    (legacy / "modA" / "core.py").rename(legacy / "modA" / "kernel.py")  # the legacy repo moved on
    edit(acceptance_file(target), "Then: t", "Then: t corrected")  # a correction: its citation is checked
    result = CliRunner().invoke(app, ["handoff", "check", str(target), "--json"])
    payload = json.loads(result.output)
    setup = next(c for c in payload["changes"] if c["change"] == "derive-setup")
    key = next(k for k in setup["keys"] if k["key"] == "RULE-001")
    assert key["tier"] == "resolved" and key["resolvedAt"] == "commit"
    assert not [f for f in payload["findings"] if f["code"] == "W_CITATION_UNRESOLVED"]
    # without the commit the same edit is unresolved
    state["sourceSnapshot"]["commit"] = ""
    state_file.write_text(json.dumps(state), encoding="utf-8")
    result = CliRunner().invoke(app, ["handoff", "check", str(target), "--json"])
    payload = json.loads(result.output)
    key = next(
        k
        for c in payload["changes"]
        if c["change"] == "derive-setup"
        for k in c["keys"]
        if k["key"] == "RULE-001"
    )
    assert key["tier"] == "asserted" and "resolvedAt" not in key
    assert [f["element"] for f in payload["findings"] if f["code"] == "W_CITATION_UNRESOLVED"] == ["RULE-001"]
