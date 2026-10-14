"""One finding model for every checker (archmap, verifier, render gate), modeled on aiup's spec_lint.

Text form: ``path:line: LEVEL CODE [element]: message``. JSON form: ``Finding.to_dict()``.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum


class Level(StrEnum):
    ERROR = "ERROR"
    WARN = "WARN"
    INFO = "INFO"


@dataclass(frozen=True)
class Finding:
    level: Level
    code: str
    message: str
    element: str | None = None  # statement id, draft_key, module/feature-package, ...
    path: str | None = None  # file the finding is about (code file, spec file, or input document)
    line: int | None = None
    pointer: str | None = None  # JSON path into the input document, e.g. $.statements[0].evidence[1]

    def to_dict(self) -> dict:
        data = asdict(self)
        data["level"] = str(self.level)
        return {k: v for k, v in data.items() if v is not None}

    def render(self) -> str:
        where = self.path or self.pointer or "-"
        if self.line is not None:
            where = f"{where}:{self.line}"
        element = f" [{self.element}]" if self.element else ""
        return f"{where}: {self.level} {self.code}{element}: {self.message}"


def error(code: str, message: str, **kw) -> Finding:
    return Finding(Level.ERROR, code, message, **kw)


def warn(code: str, message: str, **kw) -> Finding:
    return Finding(Level.WARN, code, message, **kw)


def info(code: str, message: str, **kw) -> Finding:
    return Finding(Level.INFO, code, message, **kw)


def failed(findings: list[Finding], strict: bool) -> bool:
    """Errors always fail; with ``strict`` warnings fail too (same rule as ``openspec validate --strict``)."""
    blocking = {Level.ERROR, Level.WARN} if strict else {Level.ERROR}
    return any(f.level in blocking for f in findings)


def summary(findings: list[Finding]) -> dict[str, int]:
    return {
        "errors": sum(f.level is Level.ERROR for f in findings),
        "warnings": sum(f.level is Level.WARN for f in findings),
        "info": sum(f.level is Level.INFO for f in findings),
    }
