from derive_spec.doctor import java_major


def test_java_major_parses_modern_and_legacy_versions():
    assert java_major('openjdk version "21.0.9" 2025-10-21 LTS') == 21
    assert java_major('java version "1.8.0_402"') == 8
    assert java_major("garbage") is None
