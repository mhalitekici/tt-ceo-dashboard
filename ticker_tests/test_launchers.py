"""Exercise the real CMD entrypoint from an unrelated directory, without a VM."""

import os
import shutil
import subprocess

import pytest

from conftest import PROJECT


@pytest.mark.skipif(os.name != "nt", reason="Windows CMD başlatıcısı")
@pytest.mark.parametrize("name", ["run_publisher.bat", "run_collect_and_confirm.bat"])
def test_launcher_without_venv_returns_two_and_never_runs_collector(tmp_path, name):
    target = tmp_path / "project with spaces" / "ticker" / name
    target.parent.mkdir(parents=True)
    shutil.copyfile(PROJECT / "ticker" / name, target)
    run = subprocess.run(["cmd.exe", "/d", "/c", str(target)], cwd=tmp_path,
                         capture_output=True, timeout=10)
    assert run.returncode == 2, run.stderr
    assert not (target.parent.parent / "output").exists()
