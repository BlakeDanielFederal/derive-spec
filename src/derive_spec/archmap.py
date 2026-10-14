"""Target architecture map: Modulith modules, their feature packages, and domain descriptions."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from derive_spec import schemas, textio
from derive_spec.findings import Finding, error, warn

# Leading verbs accepted for verb-noun feature package names. Not exhaustive: unknown verbs only warn.
VERBS = frozenset(
    [
        "accept",
        "add",
        "allocate",
        "apply",
        "approve",
        "archive",
        "assign",
        "authorize",
        "book",
        "calculate",
        "cancel",
        "capture",
        "change",
        "charge",
        "check",
        "close",
        "collect",
        "complete",
        "confirm",
        "create",
        "deliver",
        "delete",
        "dispatch",
        "enroll",
        "estimate",
        "expire",
        "export",
        "fulfil",
        "fulfill",
        "generate",
        "get",
        "handle",
        "import",
        "invite",
        "issue",
        "list",
        "lock",
        "login",
        "logout",
        "manage",
        "match",
        "merge",
        "notify",
        "onboard",
        "open",
        "order",
        "pay",
        "place",
        "post",
        "price",
        "process",
        "publish",
        "purchase",
        "rate",
        "receive",
        "reconcile",
        "record",
        "refund",
        "register",
        "reject",
        "release",
        "remove",
        "renew",
        "report",
        "request",
        "reserve",
        "reset",
        "resolve",
        "restore",
        "return",
        "review",
        "revoke",
        "schedule",
        "search",
        "send",
        "settle",
        "ship",
        "sign",
        "submit",
        "subscribe",
        "suspend",
        "sync",
        "track",
        "transfer",
        "unlock",
        "update",
        "upload",
        "validate",
        "verify",
        "view",
        "void",
        "withdraw",
    ]
)

SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


@dataclass(frozen=True)
class FeaturePackage:
    module: str
    name: str
    purpose: str | None = None
    proposed: bool = False
    approved_by: str | None = None

    @property
    def key(self) -> str:
        return f"{self.module}/{self.name}"


@dataclass
class Module:
    name: str
    domain: str
    id_prefix: str
    feature_packages: dict[str, FeaturePackage] = field(default_factory=dict)


@dataclass
class ArchMap:
    modules: dict[str, Module]
    base_package: str | None = None
    source_roots: list[str] = field(default_factory=lambda: ["src/main/java"])
    exclude: list[str] = field(default_factory=list)
    naming: str = "verb-noun"

    def feature_package(self, module: str, name: str) -> FeaturePackage | None:
        mod = self.modules.get(module)
        return mod.feature_packages.get(name) if mod else None

    def prefix_for(self, module: str) -> str:
        return self.modules[module].id_prefix

    def all_feature_packages(self) -> list[FeaturePackage]:
        return [fp for m in self.modules.values() for fp in m.feature_packages.values()]


class ArchMapError(ValueError):
    def __init__(self, findings: list[Finding]):
        self.findings = findings
        super().__init__("; ".join(f.render() for f in findings))


def default_prefix(module: str) -> str:
    letters = re.sub(r"[^a-z]", "", module.lower()).upper()
    return letters[:3] if len(letters) >= 2 else (letters + "XX")[:2]


def parse(data: dict, source: str = "architecture-map.yaml") -> tuple[ArchMap | None, list[Finding]]:
    """Validate and build an ``ArchMap``. Returns ``(None, findings)`` when there are blocking errors."""
    findings = [
        error("E_ARCHMAP_SCHEMA", msg, path=source, pointer=ptr)
        for ptr, msg in schemas.errors(schemas.ARCHITECTURE_MAP, data)
    ]
    if findings:
        return None, findings

    modules: dict[str, Module] = {}
    prefixes: dict[str, str] = {}
    for name, raw in data["modules"].items():
        prefix = raw.get("id_prefix") or default_prefix(name)
        if prefix in prefixes:
            findings.append(
                error(
                    "E_ARCHMAP_PREFIX",
                    f"id prefix {prefix} is used by modules {prefixes[prefix]} and {name}; set id_prefix explicitly",
                    element=name,
                    path=source,
                )
            )
        prefixes.setdefault(prefix, name)
        module = Module(name=name, domain=raw["domain"], id_prefix=prefix)
        for entry in raw["feature_packages"]:
            fp = (
                FeaturePackage(module=name, name=entry)
                if isinstance(entry, str)
                else FeaturePackage(
                    module=name,
                    name=entry["name"],
                    purpose=entry.get("purpose"),
                    proposed=entry.get("proposed", False),
                    approved_by=entry.get("approved_by"),
                )
            )
            if fp.name in module.feature_packages:
                findings.append(
                    error("E_ARCHMAP_DUP_FP", "feature package listed twice", element=fp.key, path=source)
                )
            module.feature_packages[fp.name] = fp
            if data.get("naming", "verb-noun") != "any" and not is_verb_noun(fp.name):
                findings.append(
                    warn(
                        "W_FP_NOT_VERB_NOUN",
                        "feature package names should be verb-noun, e.g. place-order",
                        element=fp.key,
                        path=source,
                    )
                )
        modules[name] = module

    amap = ArchMap(
        modules=modules,
        base_package=data.get("base_package"),
        source_roots=data.get("source_roots") or ["src/main/java"],
        exclude=data.get("exclude") or [],
        naming=data.get("naming", "verb-noun"),
    )
    blocking = any(f.level == "ERROR" for f in findings)
    return (None if blocking else amap), findings


def is_verb_noun(name: str) -> bool:
    parts = name.split("-")
    return len(parts) >= 2 and parts[0] in VERBS


def load(path: Path) -> ArchMap:
    """Load and validate; raises ``ArchMapError`` on blocking errors (warnings are dropped)."""
    if not path.exists():
        raise ArchMapError([error("E_ARCHMAP_MISSING", "architecture map not found", path=str(path))])
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    amap, findings = parse(data, source=path.name)
    if amap is None:
        raise ArchMapError([f for f in findings if f.level == "ERROR"])
    return amap


# -- Modulith import ----------------------------------------------------------------------------------


# String literals are matched (and kept) so a "/*" inside an annotation argument cannot open a comment.
_JAVA_COMMENT_OR_STRING = re.compile(r'"(?:\\.|[^"\\\n])*"|/\*.*?\*/|//[^\n]*', re.S)
# The annotation itself, bare or fully qualified, with or without arguments. ``@NamedInterface``, imports
# and mentions in comments do not match.
_APPLICATION_MODULE = re.compile(r"@(?:org\.springframework\.modulith\.)?ApplicationModule\b")


def _strip_comments(java: str) -> str:
    return _JAVA_COMMENT_OR_STRING.sub(lambda m: m.group(0) if m.group(0).startswith('"') else " ", java)


def is_application_module(package_info: str) -> bool:
    """True when a ``package-info.java`` declares ``@ApplicationModule`` (not just names it)."""
    return bool(_APPLICATION_MODULE.search(_strip_comments(package_info)))


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _module_domain(package_info: str, fallback: str) -> str:
    """The package javadoc as one line (block tags, HTML and ``{@code x}`` markup removed)."""
    m = re.search(r"/\*\*(.*?)\*/", package_info, re.S)
    if not m:
        return fallback
    lines = [line.strip().lstrip("*").strip() for line in m.group(1).splitlines()]
    body = " ".join(line for line in lines if line and not line.startswith("@"))
    body = re.sub(r"\{@\w+\s+([^}]*)\}", r"\1", body)
    body = " ".join(re.sub(r"<[^>]+>", " ", body).split())
    return body if len(body) >= 3 else fallback


def import_modulith(target_root: Path, technical: set[str]) -> tuple[dict, list[Finding]]:
    """Derive an architecture-map document from a Spring Modulith repo.

    A module is a package whose ``package-info.java`` carries an actual ``@ApplicationModule``
    annotation; ``@NamedInterface`` packages never count. The base package is the common parent of the
    module packages and a module's name is its first package segment under the base. Feature packages are
    a module's immediate sub-packages minus ``technical`` ones (api/dto/util/…). The module javadoc seeds
    the domain text.

    Returns the document plus warnings: modules left without any feature package (kept, so the user can
    add one by hand; names are never invented) and nested modules folded into their parent.
    """
    src = target_root / "src" / "main" / "java"
    if not src.is_dir():
        raise ArchMapError(
            [error("E_ARCHMAP_IMPORT", f"no src/main/java under {target_root}", path=str(src))]
        )
    found: dict[Path, str] = {}
    for info in sorted(src.rglob("package-info.java")):
        text = textio.read_text(info)
        if is_application_module(text):
            found[info.parent] = text
    if not found:
        raise ArchMapError(
            [error("E_ARCHMAP_IMPORT", "no @ApplicationModule package-info.java found", path=str(src))]
        )

    base_dir = Path(os.path.commonpath([str(p) for p in found]))
    if base_dir in found:  # a single module, or every other module nests inside this one
        base_dir = base_dir.parent
    base_parts = base_dir.relative_to(src).parts

    modules: dict[str, dict] = {}
    warnings: list[Finding] = []
    for app_dir in sorted(found):  # parents sort before the packages nested in them
        text = found[app_dir]
        info_path = (app_dir / "package-info.java").relative_to(target_root).as_posix()
        package = ".".join(app_dir.relative_to(src).parts)
        name = _slug(app_dir.relative_to(base_dir).parts[0])
        if name in modules:
            warnings.append(
                warn(
                    "W_ARCHMAP_NESTED_MODULE",
                    f"@ApplicationModule {package} lies inside module {name}; folded into {name}",
                    element=name,
                    path=info_path,
                )
            )
            continue
        m = re.search(r'displayName\s*=\s*"([^"]*)"', _strip_comments(text))
        display = (m.group(1) if m else "") or name
        subs = sorted(p.name for p in app_dir.iterdir() if p.is_dir())
        fps = [{"name": _slug(s)} for s in subs if s not in technical and _slug(s)]
        if not fps:
            why = f"every sub-package is technical: {', '.join(subs)}" if subs else "no sub-packages"
            warnings.append(
                warn(
                    "W_ARCHMAP_NO_FEATURE_PACKAGES",
                    f"module {name} has no feature packages ({why}); add one by hand before assigning "
                    "code to it",
                    element=name,
                    path=info_path,
                )
            )
        modules[name] = {"domain": _module_domain(text, f"{display} module."), "feature_packages": fps}

    doc: dict = {"version": 1}
    if base_parts:
        doc["base_package"] = ".".join(base_parts)
    doc.update({"source_roots": ["src/main/java"], "naming": "any", "modules": modules})
    return doc, warnings
