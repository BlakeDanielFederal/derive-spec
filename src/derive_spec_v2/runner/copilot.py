"""GitHub Copilot CLI headless adapter: ``copilot -p "<prompt>" --silent``.

Verified against copilot 1.0.101: ``-p`` executes a prompt non-interactively,
``-s/--silent`` outputs only the agent response. The CLI has no separate
read-only permission mode for ``-p``; read-only discipline rests on the prompt
(the UNTRUSTED block), the cwd, and the orchestrator-writes contract — noted in
the README and the doctor output. ``extra_args`` covers version drift
(``--model``, ``--reasoning-effort``, ``--allow-all-tools`` ...).
"""

from __future__ import annotations

from derive_spec_v2.runner.base import Runner, RunnerCall, RunnerResult


class CopilotRunner(Runner):
    name = "copilot"

    def command(self, call: RunnerCall) -> list[str]:
        argv = ["copilot"]
        argv += self.extra_args
        argv += ["-p", call.prompt, "--silent"]
        return argv

    def reply_text(self, result: RunnerResult) -> str:
        return result.stdout.strip()
