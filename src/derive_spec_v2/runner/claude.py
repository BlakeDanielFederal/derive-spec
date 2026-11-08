"""Claude Code headless adapter: ``claude -p`` with a JSON result envelope.

Verified against claude 2.1.311: ``-p``, ``--input-format text``,
``--output-format json`` (single result envelope with ``result`` and
``total_cost_usd``), ``--model``, ``--disallowedTools``; and against 2.1.319:
``--tools``, ``--safe-mode``, ``--strict-mcp-config``.

A read-only call is isolated (D8): ``--tools Read,Grep,Glob`` offers only the
file-reading tools; ``--safe-mode`` loads no CLAUDE.md, hooks, skills, plugins
or MCP servers — neither the legacy repo's (the cwd) nor the user's own — while
auth, model selection and the built-in tools work normally; ``--strict-mcp-config``
skips every MCP configuration; ``--disallowedTools`` stays as a second guard.
``--bare`` is NOT used: it skips the keychain login real runs depend on. The
orchestrator writes files, never the runner. ``ds2 doctor`` warns
(``W_RUNNER_ISOLATION``) when ``claude --help`` lacks ``--tools`` or ``--safe-mode``.
"""

from __future__ import annotations

import json

from derive_spec_v2.runner.base import READ_ONLY_DENY, READ_ONLY_TOOLS, Runner, RunnerCall, RunnerResult


class ClaudeRunner(Runner):
    name = "claude"

    def command(self, call: RunnerCall) -> list[str]:
        argv = ["claude", "-p", "--input-format", "text", "--output-format", "json"]
        argv += self.extra_args
        model = call.model or self.default_model
        if model:
            argv += ["--model", model]
        if call.max_turns:
            argv += ["--max-turns", str(call.max_turns)]
        if call.read_only:
            argv += ["--tools", READ_ONLY_TOOLS, "--safe-mode", "--strict-mcp-config"]
            argv += ["--disallowedTools", READ_ONLY_DENY]
        return argv

    def stdin_payload(self, call: RunnerCall) -> str:
        return call.prompt

    def _envelope(self, stdout: str) -> dict | None:
        """The result envelope. claude can print warning/model lines to stdout
        before the envelope (e.g. 'unrecognized_model' with a custom
        ANTHROPIC_MODEL), so parse the LAST JSON line shaped like a result;
        fall back to the whole stdout for single-object output."""
        for line in reversed(stdout.splitlines()):
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                loaded = json.loads(line)
            except ValueError:
                continue
            if isinstance(loaded, dict) and ("result" in loaded or "is_error" in loaded):
                return loaded
        try:
            loaded = json.loads(stdout)
        except ValueError:
            return None
        return loaded if isinstance(loaded, dict) else None

    def reply_text(self, result: RunnerResult) -> str:
        envelope = self._envelope(result.stdout)
        if envelope is None:
            return result.stdout.strip()  # plain-text mode fallback
        if envelope.get("is_error"):
            return ""
        return str(envelope.get("result") or "")

    def extract_cost(self, stdout: str) -> float | None:
        envelope = self._envelope(stdout)
        if envelope is None:
            return None
        cost = envelope.get("total_cost_usd")
        return float(cost) if isinstance(cost, int | float) else None

    def error_text(self, result: RunnerResult) -> str:
        """An error envelope carries the API error in ``result`` (observed live:
        'API Error: Request rejected (429) · ... session usage limit ...')."""
        envelope = self._envelope(result.stdout)
        if envelope is not None and envelope.get("is_error"):
            text = str(envelope.get("result") or "").strip()
            if text:
                return text[:300]
        return super().error_text(result)
