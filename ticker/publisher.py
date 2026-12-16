"""Read-only source verification and atomic IIS CSV publication. Run once."""

import argparse
import csv
import errno
import hashlib
import json
import os
import tempfile
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from forinvest.config import OutputPaths, load_output_paths, load_settings, read_ini
from forinvest.errors import DashboardError
from forinvest.storage import OPERATIONAL_COLUMNS, _check_destination, atomic_state, audit_lock, file_lock
from ticker.contract import MAX_BYTES, validate


def read_bounded(path: Path, limit: int = MAX_BYTES) -> bytes:
    _check_destination(path)
    with path.open("rb") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"Dosya boyut sınırını aşıyor: {path.name}")
    return data


@contextmanager
def existing_lock(path: Path):
    """Participate in producer byte locks without creating/writing source files."""
    _check_destination(path)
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
    _check_destination(path)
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


def check_environment(paths, env):
    if env not in {"TEST", "PROD"} or paths.environment != env:
        raise ValueError("Yayın ortamı geçersiz")


def confirm_snapshot(paths: OutputPaths, source: Path, record: dict) -> None:
    """Called ONLY by collector.run's committed observer while .run.lock is held."""
    if source.resolve() != paths.source or record["status"] != "success" or record["output_code"] != "OK":
        raise ValueError("Başarılı üretici snapshot'ı bekleniyor")
    data = read_bounded(source)
    snapshot = validate(data)
    if len(snapshot.rows) != int(record["valid_count"]):
        raise ValueError("Üretici sonucu ve snapshot satır sayısı farklı")
    details = json.loads(record["source_results"])
    check_environment(paths, details["environment"])
    digest = hashlib.sha256(data).hexdigest()
    if details["sha256"] != digest:
        raise ValueError("Denetim özeti farklı")
    receipt = dict(version=2, run_id=record["run_id"], sha256=digest,
                   metadata_sha256=hashlib.sha256(record["source_results"].encode()).hexdigest(),
                   row_count=len(snapshot.rows), snapshot_timestamp=snapshot.timestamp,
                   committed_at=datetime.now(timezone.utc).isoformat())
    with existing_lock(audit_lock(paths.audit)):
        verify_audit(paths.audit, receipt, len(snapshot.rows))
    atomic_write(paths.receipt, (json.dumps(receipt, ensure_ascii=False) + "\n").encode(), json.loads)


def verify_audit(path: Path, receipt: dict, row_count: int) -> dict:
    # Stream the append-only history. No fixed number of indicators or last-row
    # assumption: a concurrent LOCKED failure can appear after a valid success.
    _check_destination(path)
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
    if hashlib.sha256(row["source_results"].encode()).hexdigest() != receipt["metadata_sha256"]:
        raise ValueError("Kaynak zamanı doğrulanamadı")
    details = json.loads(row["source_results"])
    if details["provider"] != "Forinvest" or details["sha256"] != receipt["sha256"]:
        raise ValueError("Denetim özeti farklı")
    return details


def publish_times(paths, snapshot, details):
    env, times = details["environment"], details["row_times"]
    check_environment(paths, env)
    page = read_bounded(paths.web_root / "index.html").decode("utf-8")
    if f'<html lang="tr" data-environment="{env}">' not in page:
        raise ValueError("Yayın ortamı site ile uyuşmuyor")
    orders = {r["SIRA"] for r in snapshot.rows}
    if set(times) != orders or any(type(t) is not int or not 10**12 <= t < 10**13 for t in times.values()):
        raise ValueError("Kaynak zamanı eksik")
    # Keep the currently served digest during the handover. Either reader sees
    # a matching version or rejects the pair without replacing the last good DOM.
    path = paths.destination.with_name("market-times.csv")
    header = "sha256,environment,SIRA,epoch_ms"
    rows = [header]
    if path.exists() and paths.destination.exists():
        current = hashlib.sha256(read_bounded(paths.destination)).hexdigest()
        if current != details["sha256"]:
            for line in read_bounded(path).decode("ascii").splitlines():
                if (line.startswith(f"{current},{env},") and line.count(",") == 3
                        and all(v.isdigit() for v in line.split(",")[2:])):
                    rows.append(line)
    rows.extend(f'{details["sha256"]},{env},{order},{times[order]}' for order in sorted(orders))
    content = ("\r\n".join(rows) + "\r\n").encode("ascii")
    if not path.exists() or read_bounded(path) != content:
        atomic_write(path, content, lambda data: data.decode("ascii"))


def publish(paths: OutputPaths, expected_run_id=None) -> dict:
    # Caller holds the publisher lock through logging. Source locks remain held
    # through os.replace, so a later collector cannot overtake publication.
    if paths.destination.parent.resolve() != paths.web_root.resolve() / "data":
        raise ValueError("Yayın data dizini symlink/junction ile yönlendirilemez")
    with existing_lock(paths.run_lock):
        with existing_lock(audit_lock(paths.audit)):
            data = retry_io(lambda: read_bounded(paths.source))
            snapshot = validate(data)
            receipt = json.loads(retry_io(lambda: read_bounded(paths.receipt, 16_384)))
            if not isinstance(receipt, dict) or set(receipt) != {
                "version", "metadata_sha256", "run_id", "sha256", "row_count", "snapshot_timestamp", "committed_at",
            } or not isinstance(receipt["run_id"], str) or not receipt["run_id"]:
                raise ValueError("Başarı makbuzu şeması geçersiz")
            if expected_run_id is not None and receipt["run_id"] != expected_run_id:
                raise ValueError("Makbuz başka bir çalıştırmaya ait")
            if str(uuid.UUID(receipt["run_id"])) != receipt["run_id"]:
                raise ValueError("Geçersiz run_id")
            digest = hashlib.sha256(data).hexdigest()
            if (receipt.get("version"), receipt.get("sha256"), receipt.get("row_count"), receipt.get("snapshot_timestamp")) != (
                    2, digest, len(snapshot.rows), snapshot.timestamp):
                raise ValueError("Kaynak CSV kesinleşmiş başarı makbuzuyla eşleşmiyor; yayın korunuyor")
            details = verify_audit(paths.audit, receipt, len(snapshot.rows))
            _check_destination(paths.destination)
            publish_times(paths, snapshot, details)
            if (paths.destination.exists() and paths.destination.stat().st_size == len(data) and
                    retry_io(lambda: read_bounded(paths.destination)) == data):
                status = "unchanged"
            else:
                atomic_write(paths.destination, data, validate)
                status = "published"
            return dict(status=status, code="OK", run_id=receipt["run_id"], sha256=digest,
                        row_count=len(snapshot.rows), snapshot_timestamp=snapshot.timestamp)


def run(paths: OutputPaths, expected_run_id=None) -> dict:
    try:
        if not paths.directory.exists():
            return dict(status="error", code="NO_SOURCE")
        with file_lock(paths.runtime / "publisher.lock"):
            try:
                result = publish(paths, expected_run_id)
            except DashboardError as exc:
                result = dict(status="skipped" if exc.code == "LOCKED" else "error", code=exc.code)
            except (OSError, ValueError, csv.Error, KeyError, TypeError) as exc:
                result = dict(status="error", code="PUBLISH_ERROR", message=str(exc))
            result["timestamp"] = datetime.now(timezone.utc).isoformat()
            if expected_run_id:
                result["run_id"] = expected_run_id
            atomic_state(paths.runtime / "publisher.json", json.dumps(result, ensure_ascii=False).encode())
            return result
    except DashboardError as exc:
        return dict(status="skipped" if exc.code == "LOCKED" else "error", code=exc.code)
    except OSError:
        return dict(status="error", code="FILE_WRITE_ERROR")


def main() -> int:
    parser = argparse.ArgumentParser(description="Kesinleşmiş CSV'yi statik ticker dizinine yayınla")
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    try:
        config = args.config.resolve()
        parser = read_ini(config)
        paths = load_output_paths(parser, config.parent)
        load_settings(parser, config.parent, paths)
        result = run(paths)
    except (OSError, ValueError, DashboardError):
        result = dict(status="error", code="CONFIG_OR_LOG_ERROR")
    print(json.dumps(result))
    return 1 if result["status"] == "error" else 0


if __name__ == "__main__":
    raise SystemExit(main())
