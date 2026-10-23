"""Phase 5: the installer, per-tool outputs, frontmatter rules, and overwrite safety."""

import re

import pytest

from derive_spec.integrations.installer import init_tools
from derive_spec.integrations.registry import TOOLS
from derive_spec.workspace import Workspace


def make_ws(tmp_path):
    ws = Workspace(tmp_path)
    ws.state.mkdir(parents=True, exist_ok=True)
    return ws


def test_installs_for_all_three_tools(tmp_path):
    ws = make_ws(tmp_path)
    report = init_tools(ws, ["claude", "copilot", "codex"])
    for skill in (
        "derive-spec-status",
        "derive-spec-analyze",
        "derive-spec-draft",
        "derive-spec-review",
        "derive-spec-publish",
        "derive-spec-handoff",
        "derive-spec-proposal",
    ):
        assert (tmp_path / f".claude/skills/{skill}/SKILL.md").exists()
        assert (tmp_path / f".github/skills/{skill}/SKILL.md").exists()
        assert (tmp_path / f".agents/skills/{skill}/SKILL.md").exists()
    assert (tmp_path / ".claude/agents/derive-spec-drafter.md").exists()
    assert (tmp_path / ".github/agents/derive-spec-drafter.agent.md").exists()
    assert (tmp_path / ".codex/agents/derive-spec-drafter.toml").exists()
    for tool, t in report.items():
        assert len(t["written"]) >= 5 and t["invoke"].startswith(TOOLS[tool].invocation_prefix)


def test_frontmatter_follows_agentskills_spec(tmp_path):
    ws = make_ws(tmp_path)
    init_tools(ws, ["claude"])
    for skill_dir in (tmp_path / ".claude/skills").iterdir():
        text = (skill_dir / "SKILL.md").read_text()
        fm = re.search(r"^---\n(.*?)\n---\n", text, re.S).group(1)
        name = re.search(r"^name: (.+)$", fm, re.M).group(1)
        desc = re.search(r"^description: (.+)$", fm, re.M)
        assert (
            name == skill_dir.name and 1 <= len(name) <= 64 and re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name)
        )
        assert desc and len(desc.group(1)) <= 1024
        assert "generatedBy:" in fm
        assert "allowed-tools" not in fm or fm.count("allowed-tools") == 1


def test_second_init_keeps_unchanged(tmp_path):
    ws = make_ws(tmp_path)
    init_tools(ws, ["claude"])
    report = init_tools(ws, ["claude"])
    assert report["claude"]["kept"] and not report["claude"]["written"]


def test_user_edits_survive_unless_force(tmp_path):
    ws = make_ws(tmp_path)
    init_tools(ws, ["claude"])
    victim = tmp_path / ".claude/skills/derive-spec-status/SKILL.md"
    victim.write_text("---\nname: derive-spec-status\n---\nuser content\n")
    with pytest.raises(FileExistsError):
        init_tools(ws, ["claude"])
    assert "user content" in victim.read_text()
    init_tools(ws, ["claude"], force=True)
    assert "user content" not in victim.read_text()


def test_unknown_tool_rejected(tmp_path):
    with pytest.raises(KeyError):
        init_tools(make_ws(tmp_path), ["emacs"])


def test_all_tools_carry_the_absence_rule(tmp_path):
    ws = make_ws(tmp_path)
    init_tools(ws, ["claude", "copilot", "codex"])
    for skill in (".claude", ".github", ".agents"):
        text = (tmp_path / f"{skill}/skills/derive-spec-draft/SKILL.md").read_text()
        assert 'version: "1.4"' in text
        assert "## unknowns" in text and '"absence": true' in text and "W_ABSENCE_UNPROVEN" in text
        assert "confirm whether customers are notified on cancellation" in text  # the worked example
    for agent in (
        ".claude/agents/derive-spec-drafter.md",
        ".github/agents/derive-spec-drafter.agent.md",
        ".codex/agents/derive-spec-drafter.toml",
    ):
        text = (tmp_path / agent).read_text()
        assert "## unknowns" in text and '"absence": true' in text
        assert "W_ABSENCE_UNPROVEN" in text and "confirm whether customers" in text
