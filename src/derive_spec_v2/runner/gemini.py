"""Google Gemini CLI headless adapter: ``gemini "<prompt>"``.

Gemini is not installed on this machine; the adapter uses the CLI's documented
positional-prompt form and is exercised through stubs. ``extra_args`` covers
``--model``/``--yolo``/output modes on the installed version.
"""

from __future__ import annotations

from derive_spec_v2.runner.base import Runner, RunnerCall, RunnerResult


class GeminiRunner(Runner):
    name = "gemini"

    def command(self, call: RunnerCall) -> list[str]:
        argv = ["gemini"]
        argv += self.extra_args
        model = call.model or self.default_model
        if model:
            argv += ["--model", model]
        argv += [call.prompt]
        return argv

    def reply_text(self, result: RunnerResult) -> str:
        return result.stdout.strip()
