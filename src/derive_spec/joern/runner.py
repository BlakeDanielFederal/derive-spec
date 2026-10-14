"""Joern execution: locate the install, run frontends, run export scripts, compute cpg_id and stats.

Frontends run directly (not through joern-parse, which drops JSSRC args). The export script applies its
own overlays via DefaultOverlays, so no joern-parse --overlaysonly is needed.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from derive_spec import textio
from derive_spec.doctor import locate_joern


class JoernError(RuntimeError):
    pass


@dataclass
class Stats:
    steps: list[dict] = field(default_factory=list)
    cpg_id: str = ""
    joern_version: str = ""
    calls_total: int = 0
    calls_unresolved: int = 0

    @property
    def unresolved_ratio(self) -> float:
        return self.calls_unresolved / self.calls_total if self.calls_total else 0.0


def joern_home() -> Path:
    joern = locate_joern()
    if joern is None:
        raise JoernError("Joern not found (see `derive-spec doctor`)")
    return joern.parent if joern.parent.name == "joern-cli" else joern.parent / "joern-cli"


def launcher(home: Path, rel: str) -> Path:
    """Resolve a launcher, accepting the Windows ``.bat`` twin (unzip-only installs, no admin)."""
    plain = home / rel
    if plain.is_file():
        return plain
    bat = home / f"{rel}.bat"
    if bat.is_file():
        return bat
    raise JoernError(f"joern launcher missing: tried {plain} and {bat}")


def is_windows() -> bool:
    import sys

    return sys.platform.startswith("win")


def joern_version(home: Path) -> str:
    for jar in (home / "lib").glob("io.joern.console-*.jar"):
        m = re.fullmatch(r"io\.joern\.console-(\d+(?:\.\d+)+)\.jar", jar.name)
        if m:
            return m.group(1)
    return "unknown"


def _run(cmd: list[str], cwd: Path, stats: Stats, log: Path | None) -> None:
    started = time.monotonic()
    import os

    # .bat launchers need cmd.exe to run as a subprocess on Windows.
    if cmd and str(cmd[0]).endswith(".bat") and is_windows():
        cmd = ["cmd", "/c", *cmd]
    sink = log.open("w") if log else open(os.devnull, "w")  # noqa: SIM115
    try:
        proc = subprocess.run(cmd, cwd=cwd, stdout=sink, stderr=subprocess.STDOUT, timeout=7200)
    finally:
        sink.close()
    elapsed = round(time.monotonic() - started, 1)
    stats.steps.append({"cmd": Path(cmd[0]).name, "seconds": elapsed})
    if proc.returncode != 0:
        tail = Path(log).read_text()[-3000:] if log else ""
        raise JoernError(f"{Path(cmd[0]).name} exited {proc.returncode}\n{tail}")


def parse_java(
    home: Path,
    source_root: Path,
    out: Path,
    stats: Stats,
    jars: list[str] | None = None,
    exclude_regex: str | None = None,
    log: Path | None = None,
) -> None:
    cmd = [
        str(launcher(home, "frontends/javasrc2cpg/bin/javasrc2cpg")),
        "-J-Xmx8g",
        str(source_root),
        "-o",
        str(out),
        "--delombok-mode",
        "no-delombok",
    ]
    if jars:
        cmd += ["--inference-jar-paths", ",".join(jars)]
    elif (source_root / "pom.xml").exists():
        cmd.append("--fetch-dependencies")
    if exclude_regex:
        cmd += ["--exclude-regex", exclude_regex]
    _run(cmd, home / "frontends", stats, log)


def parse_js(
    home: Path,
    source_root: Path,
    out: Path,
    stats: Stats,
    exclude_regex: str | None = None,
    log: Path | None = None,
) -> None:
    cmd = [str(launcher(home, "frontends/jssrc2cpg/bin/jssrc2cpg")), str(source_root), "-o", str(out)]
    if exclude_regex:
        cmd += ["--exclude-regex", exclude_regex]
    _run(cmd, home / "frontends", stats, log)


def export(
    home: Path,
    script: Path,
    cpg_file: Path,
    out: Path,
    stats: Stats,
    flows: bool = True,
    methods_file: Path | None = None,
    log: Path | None = None,
) -> None:
    cmd = [
        str(launcher(home, "joern")),
        "-J-Xmx8g",
        "--script",
        str(script),
        "--param",
        f"cpgFile={cpg_file}",
        "--param",
        f"out={out}",
        "--param",
        f"flows={'true' if flows else 'false'}",
    ]
    if methods_file:
        cmd += ["--param", f"methodsFile={methods_file}"]
    _run(cmd, cpg_file.parent, stats, log)


def compute_cpg_id(source_root: Path, extras: dict[str, str]) -> str:
    """Hash of (file paths + sha256 + Joern version + flags). Changes only when inputs change."""
    h = hashlib.sha256()
    for k, v in sorted(extras.items()):
        h.update(f"{k}={v}|".encode())
    for path in sorted(source_root.rglob("*")):
        if not path.is_file() or any(
            part in {".git", "target", "node_modules", ".derive-spec"} for part in path.parts
        ):
            continue
        h.update(path.relative_to(source_root).as_posix().encode() + b"=")
        h.update(textio.sha256_file(path).encode() + b"\n")
    return h.hexdigest()[:16]


def unresolved_stats(java_raw: dict) -> tuple[int, int]:
    calls = [c for m in java_raw.get("methods", []) for c in m.get("calls", [])]
    unresolved = [c for c in calls if "<unresolved" in c.get("methodFullName", "")]
    return len(calls), len(unresolved)
