"""Environment checks: what each pipeline stage needs, and how to get it."""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class Check:
    name: str
    ok: bool
    detail: str
    needed_for: list[str] = field(default_factory=list)
    hint: str = ""
    optional: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def _run(cmd: list[str], timeout: int = 30) -> tuple[int, str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, str(exc)
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def java_major(version_output: str) -> int | None:
    m = re.search(r'version "(\d+)(?:\.(\d+))?', version_output)
    if not m:
        return None
    major = int(m.group(1))
    # Java 8 and older report "1.8.0_x".
    return int(m.group(2)) if major == 1 and m.group(2) else major


def joern_candidates() -> list[Path]:
    """Places joern is put on Unix and Windows (user-writable only — no admin).

    Windows installs (the release just unzips) keep `.bat` launchers next to the sh ones.
    """
    import os

    paths: list[Path] = []
    for name in ("joern", "joern.bat"):
        found = shutil.which(name)
        if found:
            paths.append(Path(found))
    homes = [
        Path.home() / "bin" / "joern" / "joern-cli",  # joern-install.sh default
        Path.home() / "joern" / "joern-cli",  # %USERPROFILE%\joern (unzipped zip)
        Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "joern" / "joern-cli",
        Path("/opt/joern/joern-cli"),
    ]
    for home in homes:
        paths += [home / "joern", home / "joern.bat"]
    return paths


def locate_joern() -> Path | None:
    for candidate in joern_candidates():
        if candidate.is_file():
            return candidate
    return None


def check_java() -> Check:
    if not shutil.which("java"):
        return Check(
            "java", False, "not found", ["graph"], "Install JDK 21 (e.g. `sdk install java 21-tem`)."
        )
    code, out = _run(["java", "-version"])
    major = java_major(out) if code == 0 else None
    ok = major is not None and major >= 21
    detail = f"Java {major}" if major else out.splitlines()[0] if out else "unknown"
    return Check("java", ok, detail, ["graph"], "" if ok else "Joern needs JDK 21 or newer.")


def check_joern() -> Check:
    path = locate_joern()
    if path is None:
        return Check(
            "joern",
            False,
            "not found on PATH or in ~/bin/joern",
            ["graph"],
            "curl -L https://github.com/joernio/joern/releases/latest/download/joern-install.sh -o joern-install.sh"
            " && bash joern-install.sh  (installs to ~/bin/joern)",
        )
    return Check("joern", True, str(path), ["graph"])


def check_openspec() -> Check:
    if not shutil.which("openspec"):
        return Check("openspec", False, "not found", ["publish"], "npm install -g @fission-ai/openspec")
    code, out = _run(["openspec", "--version"])
    return Check("openspec", code == 0, out.splitlines()[-1] if out else "unknown", ["publish"])


def check_maven() -> Check:
    if not shutil.which("mvn"):
        return Check(
            "mvn",
            False,
            "not found",
            ["graph"],
            "Joern's --fetch-dependencies resolves the classpath through Maven; install it (brew install maven).",
            optional=True,
        )
    code, out = _run(["mvn", "-v"])
    first = out.splitlines()[0] if out else "unknown"
    return Check("mvn", code == 0, first, ["graph"], optional=True)


def check_self_on_path() -> Check:
    found = shutil.which("derive-spec")
    if found:
        return Check("derive-spec on PATH", True, found, ["agents"])
    return Check(
        "derive-spec on PATH",
        False,
        "the agent's shell cannot run `derive-spec`",
        ["agents"],
        "uv tool install --editable <path-to-derive-spec>  (puts it in ~/.local/bin)",
    )


def check_docker() -> Check:
    if not shutil.which("docker"):
        return Check(
            "docker", False, "not found", ["graph"], "Only needed as a Joern fallback.", optional=True
        )
    code, out = _run(["docker", "--version"])
    return Check("docker", code == 0, out, ["graph"], optional=True)


def run_checks() -> list[Check]:
    return [
        check_java(),
        check_joern(),
        check_maven(),
        check_openspec(),
        check_self_on_path(),
        check_docker(),
    ]
