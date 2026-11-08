"""OpenAI Codex CLI headless adapter: ``codex exec "<prompt>"``.

Codex is not installed on this machine; the adapter uses only long-stable
surface (``codex exec [PROMPT]``, ``--sandbox read-only``) and is exercised
through stubs and the custom-runner escape hatch. ``extra_args`` covers JSON
output modes (``--json``) on versions that support them — though an event
stream is not an answer: a ``turn.completed`` event fails the result schema.

The prompt stays POSITIONAL: ``codex exec --help`` could not be checked for a
stdin prompt (``-``) when this was last reviewed (2026-11-08, codex not
installed), so stdin is not assumed. A prompt past the OS argv limit therefore
cannot start the process; that is ``E_RUNNER_FAILED`` (exit 2, nothing
journaled) — use a custom runner that reads stdin for such estates.
"""

from __future__ import annotations

from derive_spec_v2.runner.base import Runner, RunnerCall, RunnerResult


class CodexRunner(Runner):
    name = "codex"

    def command(self, call: RunnerCall) -> list[str]:
        argv = ["codex", "exec"]
        if call.read_only:
            argv += ["--sandbox", "read-only"]
        argv += self.extra_args
        model = call.model or self.default_model
        if model:
            argv += ["--model", model]
        argv += [call.prompt]
        return argv

    def reply_text(self, result: RunnerResult) -> str:
        return result.stdout.strip()
