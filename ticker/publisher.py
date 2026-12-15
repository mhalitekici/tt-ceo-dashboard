"""Read-only source verification and atomic IIS CSV publication. Run once."""

import argparse
import csv
import errno
import hashlib
import json
import logging
import os
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

from matriks.errors import DashboardError
from matriks.storage import OPERATIONAL_COLUMNS, file_lock
from ticker.contract import MAX_BYTES, validate


@dataclass(frozen=True)
class Paths:
    source_directory: Path
    web_root: Path
    state_directory: Path
    log_directory: Path

    @property
    def source(self):
        return self.source_directory / "borsa_data_output.csv"

    @property
    def audit(self):
        return self.source_directory / "operation_log.csv"

    @property
    def receipt(self):
        return self.state_directory / "commit.json"

    @property
    def destination(self):
        return self.web_root / "data" / "market.csv"


def load_paths(config: Path) -> Paths:
    config = config.resolve()
    values = json.loads(config.read_text(encoding="utf-8-sig"))
    fields = ("source_directory", "web_root", "state_directory", "log_directory")
    if set(values) != set(fields) or any(not isinstance(values[k], str) or not values[k].strip() for k in fields):
        raise ValueError("Publisher yapılandırmasında yalnızca dört dizin alanı bulunmalıdır")
    paths = Paths(*((config.parent / values[k]).resolve() for k in fields))
    private = (paths.source_directory, paths.state_directory, paths.log_directory,
               Path(__file__).resolve().parents[1], config.parent)
    if any(p == paths.web_root or p.is_relative_to(paths.web_root) for p in private):
        raise ValueError("Web kökü proje, yapılandırma, kaynak, durum veya log dizinini içeremez")
    if paths.web_root.is_relative_to(paths.source_directory):
        raise ValueError("Web kökü ana output altında olamaz")
    for p in (paths.state_directory, paths.log_directory):
        if p.is_relative_to(paths.source_directory) or paths.source_directory.is_relative_to(p):
            raise ValueError("Publisher durum/log dizinleri ana output ile ayrı olmalıdır")
    return paths


def check_file(path: Path) -> None:
    if path.is_symlink() or (path.exists() and path.stat().st_nlink > 1):
        raise OSError(f"Symlink/hardlink dosyası kabul edilmez: {path}")


def read_bounded(path: Path, limit: int = MAX_BYTES) -> bytes:
    check_file(path)
    with path.open("rb") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"Dosya boyut sınırını aşıyor: {path.name}")
    return data


@contextmanager
def existing_lock(path: Path):
    """Participate in producer byte locks without creating/writing source files."""
    check_file(path)
    with path.open("rb") as handle:
        if os.fstat(handle.fileno()).st_size < 1:
            raise ValueError(f"Üretici kilidi henüz hazırlanmamış: {path.name}")
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBRLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_SH | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno in {errno.EACCES, errno.EAGAIN, errno.EDEADLK} or getattr(exc, "winerror", None) in {32, 33}:
                raise DashboardError("LOCKED", f"Üretici/operasyon kilidi meşgul: {path.name}") from exc
            raise
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def retry_io(action, attempts=4):
    for attempt in range(attempts):
        try:
            return action()
        except OSError as exc:
            transient = isinstance(exc, PermissionError) or getattr(exc, "winerror", None) in {32, 33}
            if not transient or attempt == attempts - 1:
                raise
            time.sleep(0.1 * (attempt + 1))


def atomic_write(path: Path, data: bytes, verifier) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    check_file(path)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", prefix=".ticker-", suffix=".tmp",
                                         dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        verified = retry_io(lambda: temporary.read_bytes())
        verifier(verified)
        if verified != data:
            raise ValueError("Geçici dosya bayt doğrulaması başarısız")
        retry_io(lambda: os.replace(temporary, path))
    finally:
        if temporary is not None and temporary.exists():
            try:
                retry_io(temporary.unlink)
            except OSError:
                pass  # .tmp is denied by IIS; preserve the publication outcome.


def confirm_snapshot(paths: Paths, source: Path, record: dict) -> None:
    """Called ONLY by main.run's committed observer while .run.lock is held."""
    if source.resolve() != paths.source or record["status"] != "success" or record["output_code"] != "OK":
        raise ValueError("Başarılı üretici snapshot'ı bekleniyor")
    data = read_bounded(source)
    snapshot = validate(data)
    if len(snapshot.rows) != int(record["valid_count"]):
        raise ValueError("Üretici sonucu ve snapshot satır sayısı farklı")
    receipt = dict(version=1, run_id=record["run_id"], sha256=hashlib.sha256(data).hexdigest(),
                   row_count=len(snapshot.rows), snapshot_timestamp=snapshot.timestamp,
                   committed_at=datetime.now(timezone.utc).isoformat())
    atomic_write(paths.receipt, (json.dumps(receipt, ensure_ascii=False) + "\n").encode(), json.loads)


def verify_audit(path: Path, receipt: dict, row_count: int) -> None:
    # Stream the append-only history. No fixed number of indicators or last-row
    # assumption: a concurrent LOCKED failure can appear after a valid success.
    check_file(path)
    with path.open("rb") as handle:
        handle.seek(-1, os.SEEK_END)
        if handle.read(1) != b"\n":
            raise ValueError("Operasyon logunun son kaydı tamamlanmamış")
    matched = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if reader.fieldnames != OPERATIONAL_COLUMNS:
            raise ValueError("Operasyon log şeması farklı")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError("Eksik operasyon kaydı")
            if row["run_id"] == receipt["run_id"]:
                matched.append(row)
    if len(matched) != 1:
        raise ValueError("Makbuz için tek ve kesinleşmiş başarı kaydı bulunamadı")
    row = matched[0]
    if (row["status"], row["mode"], row["output_code"], row["error_message"]) != ("success", "LIVE", "OK", ""):
        raise ValueError("Makbuz çalışma kaydı başarılı değil")
    if int(row["valid_count"]) != row_count or not 0 <= int(row["required_count"]) <= row_count:
        raise ValueError("Operasyon kaydı ve CSV satır sayısı uyuşmuyor")


def publish(paths: Paths) -> dict:
    # Caller holds the publisher lock through logging. Source locks remain held
    # through os.replace, so a later collector cannot overtake publication.
    if paths.destination.parent.resolve() != paths.web_root.resolve() / "data":
        raise ValueError("Yayın data dizini symlink/junction ile yönlendirilemez")
    with existing_lock(paths.source_directory / ".run.lock"):
        with existing_lock(paths.audit.with_suffix(".csv.lock")):
            data = retry_io(lambda: read_bounded(paths.source))
            snapshot = validate(data)
            receipt = json.loads(retry_io(lambda: read_bounded(paths.receipt, 16_384)))
            if not isinstance(receipt, dict) or set(receipt) != {
                "version", "run_id", "sha256", "row_count", "snapshot_timestamp", "committed_at",
            } or not isinstance(receipt["run_id"], str) or not receipt["run_id"]:
                raise ValueError("Başarı makbuzu şeması geçersiz")
            digest = hashlib.sha256(data).hexdigest()
            if (receipt.get("version"), receipt.get("sha256"), receipt.get("row_count"), receipt.get("snapshot_timestamp")) != (
                    1, digest, len(snapshot.rows), snapshot.timestamp):
                raise ValueError("Kaynak CSV kesinleşmiş başarı makbuzuyla eşleşmiyor; yayın korunuyor")
            verify_audit(paths.audit, receipt, len(snapshot.rows))
            check_file(paths.destination)
            if (paths.destination.exists() and paths.destination.stat().st_size == len(data) and
                    retry_io(lambda: read_bounded(paths.destination)) == data):
                status = "unchanged"
            else:
                atomic_write(paths.destination, data, validate)
                status = "published"
            return dict(status=status, code="OK", run_id=receipt["run_id"], sha256=digest,
                        row_count=len(snapshot.rows), snapshot_timestamp=snapshot.timestamp)


def run(paths: Paths) -> dict:
    try:
        with file_lock(paths.state_directory / "publisher.lock"):
            try:
                result = publish(paths)
            except DashboardError as exc:
                result = dict(status="skipped" if exc.code == "LOCKED" else "error", code=exc.code, message=str(exc))
            except (OSError, ValueError, UnicodeError, csv.Error, KeyError, TypeError) as exc:
                result = dict(status="error", code="PUBLISH_ERROR", message=str(exc))
            result["timestamp"] = datetime.now(timezone.utc).isoformat()
            paths.log_directory.mkdir(parents=True, exist_ok=True)
            # Private JSONL, capped at about 6 MB; created only under our lock.
            handler = RotatingFileHandler(paths.log_directory / "publisher.jsonl", maxBytes=1_000_000,
                                          backupCount=5, encoding="utf-8")
            try:
                handler.setFormatter(logging.Formatter("%(message)s"))
                handler.emit(logging.LogRecord("ticker", logging.INFO, "", 0,
                                               json.dumps(result, ensure_ascii=False), (), None))
            finally:
                handler.close()
            return result
    except DashboardError as exc:
        return dict(status="skipped", code=exc.code, message=str(exc))


def main() -> int:
    parser = argparse.ArgumentParser(description="Kesinleşmiş CSV'yi statik ticker dizinine yayınla")
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = run(load_paths(args.config))
    except (OSError, ValueError, DashboardError) as exc:
        result = dict(status="error", code="CONFIG_OR_LOG_ERROR", message=str(exc))
    print(json.dumps(result, ensure_ascii=False))
    return 1 if result["status"] == "error" else 0


if __name__ == "__main__":
    raise SystemExit(main())
