"""Best-effort compile classpath for Joern's type resolution (``--inference-jar-paths``).

Joern's own ``--fetch-dependencies`` is all-or-nothing: in ncr-dev, a handful of vendored jars (Pentaho Kettle,
Saxon) that Maven cannot resolve make it drop *every* dependency. Here we let Maven resolve what it can from a
temporary copy of the POM, remove the artifacts it reports as unresolvable, retry, and then add the jars that
legacy projects vendor in the tree (``libs/``, ``WEB-INF/lib``).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

POM_NS = "http://maven.apache.org/POM/4.0.0"
_UNRESOLVED = re.compile(r"dependency:\s+([\w.\-]+):([\w.\-]+):(?:jar|war|pom)(?::[\w.\-]+)?:([\w.\-]+)")
VENDORED_GLOBS = (
    "libs/**/*.jar",
    "lib/**/*.jar",
    "src/main/webapp/WEB-INF/lib/*.jar",
    "WebContent/WEB-INF/lib/*.jar",
)
MAX_ROUNDS = 6


@dataclass
class Classpath:
    jars: list[str] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)  # g:a:v Maven could not resolve
    vendored: list[str] = field(default_factory=list)
    source: str = "none"  # maven | maven-partial | vendored-only | none
    log: list[str] = field(default_factory=list)


def _strip_dependency(root: ET.Element, group: str, artifact: str) -> bool:
    removed = False
    for deps in root.iter(f"{{{POM_NS}}}dependencies"):
        for dep in list(deps):
            g = dep.findtext(f"{{{POM_NS}}}groupId")
            a = dep.findtext(f"{{{POM_NS}}}artifactId")
            if g == group and a == artifact:
                deps.remove(dep)
                removed = True
    return removed


def _exclude_everywhere(root: ET.Element, group: str, artifact: str) -> bool:
    """Exclude a transitive artifact from every declared dependency (it is not declared directly)."""
    touched = False
    for deps in root.iter(f"{{{POM_NS}}}dependencies"):
        for dep in deps:
            if dep.findtext(f"{{{POM_NS}}}systemPath"):
                continue
            exclusions = dep.find(f"{{{POM_NS}}}exclusions")
            if exclusions is None:
                exclusions = ET.SubElement(dep, f"{{{POM_NS}}}exclusions")
            ex = ET.SubElement(exclusions, f"{{{POM_NS}}}exclusion")
            ET.SubElement(ex, f"{{{POM_NS}}}groupId").text = group
            ET.SubElement(ex, f"{{{POM_NS}}}artifactId").text = artifact
            touched = True
    return touched


def _vendored(project: Path) -> list[str]:
    jars: set[str] = set()
    for pattern in VENDORED_GLOBS:
        jars.update(str(p) for p in project.glob(pattern) if "/target/" not in str(p))
    return sorted(jars)


def build(project: Path, offline: bool = True, mvn: str | None = None) -> Classpath:
    project = project.resolve()
    result = Classpath(vendored=_vendored(project))
    pom = project / "pom.xml"
    mvn = mvn or shutil.which("mvn")
    if not pom.exists() or not mvn:
        result.jars = list(result.vendored)
        result.source = "vendored-only" if result.vendored else "none"
        result.log.append("no pom.xml or mvn; using vendored jars only")
        return result

    ET.register_namespace("", POM_NS)
    text = (
        pom.read_text(encoding="utf-8")
        .replace("${project.basedir}", str(project))
        .replace("${basedir}", str(project))
    )
    tree = ET.ElementTree(ET.fromstring(text))
    parent_rel = tree.getroot().find(f"{{{POM_NS}}}parent/{{{POM_NS}}}relativePath")
    if parent_rel is not None and parent_rel.text:
        parent_rel.text = str((project / parent_rel.text).resolve())

    with tempfile.TemporaryDirectory(prefix="derive-spec-cp-") as tmp:
        tmp_pom = Path(tmp) / "pom.xml"
        out = Path(tmp) / "cp.txt"
        for round_no in range(1, MAX_ROUNDS + 1):
            tree.write(tmp_pom, encoding="utf-8", xml_declaration=True)
            cmd = [
                mvn,
                "-B",
                "-q",
                "-f",
                str(tmp_pom),
                "dependency:build-classpath",
                "-DincludeScope=compile",
                f"-Dmdep.outputFile={out}",
            ]
            if offline:
                cmd.insert(1, "-o")
            proc = subprocess.run(cmd, capture_output=True, text=True, cwd=project, timeout=600)
            if proc.returncode == 0 and out.exists():
                maven_jars = [j for j in out.read_text().strip().split(os.pathsep) if j]
                result.jars = sorted(set(maven_jars) | set(result.vendored))
                result.source = "maven-partial" if result.dropped else "maven"
                result.log.append(f"round {round_no}: resolved {len(maven_jars)} jars")
                return result
            missing = sorted(set(_UNRESOLVED.findall(proc.stdout + proc.stderr)))
            stripped = [
                f"{g}:{a}:{v}"
                for g, a, v in missing
                if _strip_dependency(tree.getroot(), g, a) or _exclude_everywhere(tree.getroot(), g, a)
            ]
            result.log.append(f"round {round_no}: unresolved {len(missing)}, stripped {len(stripped)}")
            if not stripped:
                result.log.append((proc.stdout + proc.stderr)[-2000:])
                break
            result.dropped.extend(stripped)

    result.jars = list(result.vendored)
    result.source = "vendored-only" if result.vendored else "none"
    return result
