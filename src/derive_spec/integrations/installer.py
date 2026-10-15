"""Install skills and the drafter subagent into agent config dirs, with safe updates.

Per tool: canonical SKILL.md files + an agent file rendered into the tool's own format,
invocation prefixes rewritten (`{{invoke:name}}` → `/derive-spec-x` or `$derive-spec-x`).

Ownership: a per-tool sha256 manifest (``.derive-spec/integrations/<tool>.manifest.json``). Files the user
edited keep their content; ``--force`` overwrites anyway.
"""

from __future__ import annotations

import hashlib
import re
from importlib import resources
from pathlib import Path

from derive_spec import __version__
from derive_spec.integrations.registry import TOOLS
from derive_spec.workspace import Workspace, atomic_write_json, atomic_write_text, read_json

AGENT_NAME = "derive-spec-drafter"
SKILLS = [
    "derive-spec-status",
    "derive-spec-analyze",
    "derive-spec-draft",
    "derive-spec-review",
    "derive-spec-publish",
    "derive-spec-handoff",
    "derive-spec-proposal",
]


def _asset_text(*parts: str) -> str:
    node = resources.files("derive_spec.integrations.assets")
    for part in parts:
        node = node.joinpath(part)
    return node.read_text(encoding="utf-8")


def _frontmatter_stamp(text: str) -> str:
    """Add the generatedBy stamp into a skill's frontmatter (tools that ignore it simply skip it)."""
    return re.sub(
        r"(^metadata:\s*\n(?:\s+\w+:.*\n)+)",
        lambda m: f'{m.group(1)}  generatedBy: "{__version__}"\n',
        text,
        count=1,
        flags=re.M,
    )


def _render_agent(tool: str) -> tuple[str, str]:
    """(filename, content) for the drafter subagent in the tool's format."""
    if tool == "codex":
        return f"{AGENT_NAME}.toml", _asset_text("agents", f"{AGENT_NAME}.codex.toml")
    text = _asset_text("agents", f"{AGENT_NAME}.md")
    if tool == "copilot":
        return f"{AGENT_NAME}.agent.md", text.replace("tools: [Bash]", "tools: [shell]")
    return f"{AGENT_NAME}.md", text


def init_tools(ws: Workspace, tool_ids: list[str], force: bool = False) -> dict:
    unknown = [t for t in tool_ids if t not in TOOLS]
    if unknown:
        raise KeyError(f"unknown tools {unknown}; known: {sorted(TOOLS)}")
    report: dict[str, dict] = {}
    for tool_id in tool_ids:
        spec = TOOLS[tool_id]
        manifest_path = ws.integrations_dir / f"{tool_id}.manifest.json"
        manifest = read_json(manifest_path, {"tool": tool_id, "version": __version__, "files": {}})
        written, kept = [], []

        def put(
            path: Path, content: str, _tool_id=tool_id, _manifest=manifest, _written=written, _kept=kept
        ) -> None:
            content = _stamp_tool(_tool_id, content)
            digest = hashlib.sha256(content.encode()).hexdigest()
            target = ws.root / path
            if target.exists():
                current = hashlib.sha256(target.read_text(encoding="utf-8").encode()).hexdigest()
                owned = _manifest["files"].get(str(path)) == current
                if current == digest:
                    _kept.append(str(path))
                elif not owned and not force:
                    raise FileExistsError(f"{path} has local edits; re-run with --force to overwrite")
                else:
                    atomic_write_text(target, content)
                    _written.append(str(path))
            else:
                atomic_write_text(target, content)
                _written.append(str(path))
            _manifest["files"][str(path)] = digest

        for skill in SKILLS:
            body = _asset_text("skills", skill, "SKILL.md")
            body = _frontmatter_stamp(body)
            put(Path(spec.skills_dir) / skill / "SKILL.md", body)
        if spec.agents_dir:
            fname, content = _render_agent(tool_id)
            put(Path(spec.agents_dir) / fname, content)
        manifest["version"] = __version__
        atomic_write_json(manifest_path, manifest)
        report[tool_id] = {
            "written": written,
            "kept": kept,
            "invoke": f"{spec.invocation_prefix}derive-spec-status",
        }
    return report


def _stamp_tool(tool_id: str, text: str) -> str:
    """Rewrite per-tool invocation prefixes inside asset bodies."""
    invoke = TOOLS[tool_id].invocation_prefix
    return re.sub(r"\{\{invoke:([\w-]+)\}\}", invoke + r"\1", text)
