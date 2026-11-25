"""Run HEAD's deleted legacy tests in temporary copies, never restore them.

Compare the current checkout with a copy that removes only the optional ticker
observer. Old test imports may predate the current LIVE-only interfaces.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]


def before_observer(text):
    text = text.replace("from collections.abc import Callable\n", "")
    text = text.replace('def run(\n    config_path: Path = ROOT / "config.txt",\n    *, on_committed: Callable[[Path, dict], None] | None = None,\n) -> dict:',
                        'def run(config_path: Path = ROOT / "config.txt") -> dict:')
    block = '''            # Optional observer runs only after the durable success audit, while
            # .run.lock is still held. Its failure must not undo an audited run.
            if on_committed is not None:
                try:
                    on_committed(snapshot_path, record.copy())
                except Exception:
                    logger.exception("Başarılı snapshot gözlemcisi çalışamadı")
'''
    if block not in text:
        raise RuntimeError("Observer bloğu değişmiş; başlangıç karşılaştırması güncellenmeli")
    return text.replace(block, "")


def main():
    names = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", "HEAD", "tests"], cwd=PROJECT, text=True).splitlines()
    codes = []
    with tempfile.TemporaryDirectory(prefix="tt-ticker-legacy-") as temporary:
        for variant in ("before-ticker-observer", "with-ticker-observer"):
            root = Path(temporary) / variant
            root.mkdir()
            for source in PROJECT.iterdir():
                if source.is_file() and source.suffix in {".py", ".txt", ".md", ".bat"}:
                    shutil.copyfile(source, root / source.name)
            if variant == "before-ticker-observer":
                (root / "main.py").write_text(before_observer((root / "main.py").read_text(encoding="utf-8")), encoding="utf-8")
            for name in names:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(subprocess.check_output(["git", "show", f"HEAD:{name}"], cwd=PROJECT))
            environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(root))
            run = subprocess.run([sys.executable, "-B", "-X", "utf8", "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"],
                                 cwd=root, env=environment, capture_output=True, text=True, encoding="utf-8", timeout=120)
            print(f"\n{variant}: pytest exit={run.returncode}\n{run.stdout}{run.stderr}")
            codes.append(run.returncode)
    # This is a diagnostic. Preserve legacy failure in the exit code.
    return max(codes)


if __name__ == "__main__":
    raise SystemExit(main())
