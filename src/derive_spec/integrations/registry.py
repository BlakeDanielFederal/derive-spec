"""Agent registry: where each tool keeps skills and subagents, and how it invokes them.

Verified paths (2026-10): Claude Code reads ``.claude/{skills,agents}`` only; Copilot CLI reads
``.github/skills`` plus ``.agents/skills``/``.claude/skills`` (dedupes by name); Codex reads
``.agents/skills`` and subagents as TOML in ``.codex/agents`` (invocation ``$derive-spec-x``).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ToolSpec:
    id: str
    skills_dir: str
    agents_dir: str | None
    agent_format: str  # md | agent.md | toml
    invocation_prefix: str


TOOLS: dict[str, ToolSpec] = {
    "claude": ToolSpec("claude", ".claude/skills", ".claude/agents", "md", "/"),
    "copilot": ToolSpec("copilot", ".github/skills", ".github/agents", "agent.md", "/"),
    "codex": ToolSpec("codex", ".agents/skills", ".codex/agents", "toml", "$"),
}
