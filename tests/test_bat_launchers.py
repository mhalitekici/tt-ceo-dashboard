"""Execute the actual launchers against a harmless temporary Python entry point."""

import json
import os
import shutil
import subprocess
import venv

import pytest
from conftest import PROJECT

pytestmark = pytest.mark.skipif(os.name != "nt", reason="BAT execution requires Windows cmd.exe")


def prepare_launcher(tmp_path, mode, *, with_python=True):
    # Spaces and ! also exercise cmd quoting and delayed expansion behavior.
    root = tmp_path / "dashboard with spaces !"
    root.mkdir()
    filename = f"run_{mode}.bat"
    shutil.copyfile(PROJECT / filename, root / filename)
    if with_python:
        venv.EnvBuilder(with_pip=False).create(root / ".venv")
    return root, root / filename


def invoke(launcher, cwd):
    command = f'"{os.environ.get("COMSPEC", "cmd.exe")}" /d /s /c ""{launcher}""'
    return subprocess.run(command, cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=30, check=False)


@pytest.mark.parametrize("mode", ["live", "test"])
@pytest.mark.parametrize("exit_code", [0, 7])
def test_bat_uses_own_venv_mode_directory_and_exit_code(tmp_path, mode, exit_code):
    root, launcher = prepare_launcher(tmp_path, mode)
    (root / "main.py").write_text(
        "import json, os, sys\n"
        "print(json.dumps({'args': sys.argv[1:], 'cwd': os.getcwd(), 'exe': sys.executable}))\n"
        f"raise SystemExit({exit_code})\n", encoding="utf-8",
    )
    result = invoke(launcher, tmp_path)
    assert result.returncode == exit_code, result.stderr
    details = json.loads(result.stdout)
    assert details["args"] == ["--mode", mode]
    assert details["cwd"] == str(root)
    assert details["exe"].casefold() == str(root / ".venv/Scripts/python.exe").casefold()


@pytest.mark.parametrize("mode", ["live", "test"])
def test_bat_missing_venv_is_failure(tmp_path, mode):
    _, launcher = prepare_launcher(tmp_path, mode, with_python=False)
    result = invoke(launcher, tmp_path)
    assert result.returncode == 2
    assert "python.exe bulunamadi" in result.stderr


@pytest.mark.parametrize("mode", ["live", "test"])
def test_bat_python_exception_is_failure(tmp_path, mode):
    root, launcher = prepare_launcher(tmp_path, mode)
    (root / "main.py").write_text("raise RuntimeError('synthetic startup error')\n", encoding="utf-8")
    result = invoke(launcher, tmp_path)
    assert result.returncode == 1
    assert "synthetic startup error" in result.stderr
