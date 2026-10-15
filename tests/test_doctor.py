import importlib.metadata
import importlib.util

from derive_spec import doctor
from derive_spec.doctor import check_python_deps, java_major


def test_java_major_parses_modern_and_legacy_versions():
    assert java_major('openjdk version "21.0.9" 2025-10-21 LTS') == 21
    assert java_major('java version "1.8.0_402"') == 8
    assert java_major("garbage") is None


def test_python_deps_ok_in_the_dev_environment():
    check = check_python_deps()
    assert check.ok
    assert check.hint == ""
    # detail reports the derive-spec version first, then every runtime dep
    for dep in ("derive-spec ", "filelock", "jsonschema", "networkx", "pydantic", "pyyaml", "typer"):
        assert dep in check.detail
    assert "missing" not in check.detail


def test_python_deps_reports_missing_with_reinstall_hint(monkeypatch):
    real_find_spec = importlib.util.find_spec

    def fake_find_spec(name, *args, **kwargs):
        if name == "networkx":
            return None
        return real_find_spec(name, *args, **kwargs)

    monkeypatch.setattr(doctor.importlib.util, "find_spec", fake_find_spec)
    check = check_python_deps()
    assert not check.ok
    assert "missing: networkx" in check.detail
    assert check.hint.startswith("uv tool install --editable . --force")


def test_python_deps_reports_all_missing(monkeypatch):
    monkeypatch.setattr(doctor.importlib.util, "find_spec", lambda name, *a, **kw: None)
    check = check_python_deps()
    assert not check.ok
    assert "missing: filelock, jsonschema, networkx, pydantic, pyyaml, typer" in check.detail


def test_python_deps_survives_an_uninstalled_package(monkeypatch):
    def fake_version(dist_name):
        raise importlib.metadata.PackageNotFoundError(dist_name)

    monkeypatch.setattr(doctor.importlib.metadata, "version", fake_version)
    check = check_python_deps()
    assert check.ok  # modules are importable; only the metadata lookup fails
    assert "derive-spec version unknown" in check.detail
