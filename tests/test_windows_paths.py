from derive_spec.joern import runner


def test_launcher_prefers_plain_then_bat(tmp_path):
    frontend = tmp_path / "frontends/javasrc2cpg/bin"
    frontend.mkdir(parents=True)
    (frontend / "javasrc2cpg.bat").write_text("@echo off\r\n")
    assert runner.launcher(tmp_path, "frontends/javasrc2cpg/bin/javasrc2cpg").name == "javasrc2cpg.bat"
    (frontend / "javasrc2cpg").write_text("#!/bin/sh\n")
    assert runner.launcher(tmp_path, "frontends/javasrc2cpg/bin/javasrc2cpg").name == "javasrc2cpg"


def test_launcher_errors_cleanly(tmp_path):
    import pytest

    with pytest.raises(runner.JoernError):
        runner.launcher(tmp_path, "frontends/none/bin/none")
