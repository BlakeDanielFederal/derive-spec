"""Label and path sanitization — the plugin's exact danger cases."""

from __future__ import annotations

from pathlib import Path

from derive_spec_v2.extract.shards import contained, safe_file, safe_label


def test_safe_label_strips_shell_and_glob_dangers() -> None:
    assert safe_label("billing`rm -rf`") == "billing'rm -rf'"
    assert safe_label("a$b") == "ab"
    assert safe_label("shard*") == "shard"
    assert safe_label("what?") == "what"
    assert safe_label("arr[0]") == "arr(0)"
    assert safe_label('say "hi"') == "say 'hi'"
    assert safe_label("a;b") == "a-b"
    assert safe_label("a&b") == "a-b"
    assert safe_label("a|b") == "a-b"
    assert safe_label("<in>out") == "(in)out"


def test_safe_label_strips_control_characters() -> None:
    assert safe_label("bad\x00\x1fname") == "badname"
    assert safe_label("del\x7f") == "del"


def test_safe_label_never_empty() -> None:
    assert safe_label("") == "unnamed"
    assert safe_label("$$$") == "unnamed"


def test_safe_file_rejects_traversal(tmp_path: Path) -> None:
    assert safe_file("src/app.py", tmp_path) == "src/app.py"
    assert safe_file("../outside.py", tmp_path) is None
    assert safe_file("a/../../escape.py", tmp_path) is None
    assert safe_file("", tmp_path) is None


def test_safe_file_rejects_absolute_escape(tmp_path: Path) -> None:
    assert safe_file("/etc/passwd", tmp_path) is None


def test_contained_detects_symlink_escape(tmp_path: Path) -> None:
    (tmp_path / "real.py").write_text("x", encoding="utf-8")
    secret = tmp_path.parent / "secret.py"
    secret.write_text("x", encoding="utf-8")
    link = tmp_path / "link.py"
    link.symlink_to(secret)
    assert contained(str(tmp_path), "real.py")
    assert not contained(str(tmp_path), "link.py")
    assert safe_file("link.py", tmp_path) is None
    secret.unlink()
