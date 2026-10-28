"""Custom runner: any headless command, the guaranteed escape hatch.

The command prefix comes from config (``runner.command``) or the
``DS2_RUNNER_CMD`` environment variable (shlex-split, config takes the value
the user chose; the env var wins when set at runtime — v1's DERIVE_SPEC_AGENT
pattern). Two prompt channels:

- a ``{prompt}`` placeholder anywhere in the prefix → the prompt is
  substituted as ONE argv element (no shell re-parse, no quoting issues):
  ``["zsh", "-i", "-c", 'ollamacode "$@"', "ollamacode", "{prompt}"]``
- no placeholder → the prompt is piped to the command's stdin.
"""

from __future__ import annotations

from derive_spec_v2.runner.base import Runner, RunnerCall, RunnerResult

PROMPT_PLACEHOLDER = "{prompt}"


class CustomRunner(Runner):
    name = "custom"

    def __init__(self, command: list[str], **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.command_prefix = list(command)

    def build(self, call: RunnerCall) -> tuple[list[str], str | None]:
        argv: list[str] = []
        substituted = False
        for part in self.command_prefix:
            if PROMPT_PLACEHOLDER in part:
                argv.append(part.replace(PROMPT_PLACEHOLDER, call.prompt))
                substituted = True
            else:
                argv.append(part)
        if not substituted:
            return argv, call.prompt
        return argv, None

    def command(self, call: RunnerCall) -> list[str]:  # pragma: no cover - via build()
        argv, _ = self.build(call)
        return argv

    def reply_text(self, result: RunnerResult) -> str:
        return result.stdout.strip()
