"""OS-backed locks, append-only audit records and verified atomic snapshots."""

import csv
import errno
import os
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import TextIO

from config import Settings
from errors import DashboardError
from processor import DATA_COLUMNS, NAN
from xml_parser import parse_decimal

OPERATIONAL_COLUMNS = [
    "execution_timestamp", "run_id", "mode", "status", "source_results", "source_count",
    "retry_count", "duration_ms", "required_count", "valid_count", "missing_fields",
    "output_code", "error_message", "data_output_updated",
]


@contextmanager
def file_lock(path: Path, timeout_seconds: float = 0) -> Iterator[None]:
    """Lock one persistent byte. Process exit releases the lock, without stale files."""
    path.parent.mkdir(parents=True, exist_ok=True)
    _check_destination(path)
    with path.open("a+b") as handle:
        if handle.seek(0, os.SEEK_END) == 0:
            handle.write(b"0")
            handle.flush()
        deadline = time.monotonic() + timeout_seconds
        while True:
            try:
                handle.seek(0)
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as exc:
                if exc.errno not in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                    raise
                if time.monotonic() >= deadline:
                    raise DashboardError("LOCKED", f"Başka bir çalıştırma kilidi tutuyor: {path}") from exc
                time.sleep(0.05)
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _check_destination(path: Path) -> None:
    if path.is_symlink() or path.resolve().parent != path.parent.resolve():
        raise OSError(f"Output dosyası symlink olamaz: {path}")
    if path.exists() and path.stat().st_nlink > 1:
        raise OSError(f"Output dosyası hard link olamaz: {path}")


def _check_operational(handle: TextIO) -> None:
    handle.seek(0)
    header = next(csv.reader(handle), None)
    if header is None:
        csv.writer(handle).writerow(OPERATIONAL_COLUMNS)
        handle.flush()
        os.fsync(handle.fileno())
    elif header != OPERATIONAL_COLUMNS:
        raise OSError("Mevcut operational.csv başlığı beklenen şemayla eşleşmiyor; dosya değiştirilmedi")
    # Do not silently append onto an incomplete record after an interrupted write.
    handle.seek(0, os.SEEK_END)
    end = handle.tell()
    if end:
        handle.seek(end - 1)
        if handle.read(1) != "\n":
            raise OSError("Operational dosyasının son satırı tamamlanmamış; dosya değiştirilmedi")


def prepare_operational(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _check_destination(path)
    with file_lock(path.with_suffix(path.suffix + ".lock"), 10):
        with path.open("a+", encoding="utf-8-sig", newline="") as handle:
            _check_operational(handle)


def append_operational(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _check_destination(path)
    with file_lock(path.with_suffix(path.suffix + ".lock"), 10):
        with path.open("a+", encoding="utf-8-sig", newline="") as handle:
            _check_operational(handle)
            handle.seek(0, os.SEEK_END)
            csv.DictWriter(handle, fieldnames=OPERATIONAL_COLUMNS).writerow(record)
            handle.flush()
            os.fsync(handle.fileno())


def validate_snapshot(path: Path, settings: Settings, mode: str) -> None:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        if reader.fieldnames != DATA_COLUMNS or len(rows) != len(settings.indicators):
            raise DashboardError("FILE_WRITE_ERROR", "Geçici CSV başlığı veya satır sayısı yanlış")
    timestamps = set()
    for row, indicator in zip(rows, settings.indicators, strict=True):
        if None in row or any(value is None for value in row.values()):
            raise DashboardError("FILE_WRITE_ERROR", "Geçici CSV sütun sayısı yanlış")
        expected = (indicator.tip, indicator.yerlesim, str(indicator.sira), indicator.veri1)
        if tuple(row[key] for key in ("TIP", "YERLESIM", "SIRA", "VERI1")) != expected:
            raise DashboardError("FILE_WRITE_ERROR", "Geçici CSV gösterge sırası/eşleştirmesi yanlış")
        timestamp = row["INSERT_TIMESTAMP"]
        try:
            if datetime.strptime(timestamp, "%d/%m/%Y %H:%M").strftime("%d/%m/%Y %H:%M") != timestamp:
                raise ValueError(timestamp)
        except ValueError as exc:
            raise DashboardError("FILE_WRITE_ERROR", "Geçici CSV timestamp formatı yanlış") from exc
        timestamps.add(timestamp)
        if indicator.value_only and (row["VERI3"] != NAN or row["VERI4"] != NAN):
            raise DashboardError("INVALID_VALUE", "Değişim kullanılmayan göstergede VERI3 ve VERI4 NaN olmalıdır")
        for key in ("VERI2", "VERI3"):
            if row[key] == NAN and (not indicator.required or (mode == "test" and settings.test_allow_nan) or (key == "VERI3" and indicator.value_only)):
                continue
            try:
                if "," in row[key]:
                    raise DashboardError("INVALID_VALUE", "CSV ondalık ayırıcısı nokta olmalıdır")
                parse_decimal(row[key])
            except DashboardError as exc:
                raise DashboardError("INVALID_VALUE", f"CSV {indicator.key}.{key}: {exc}") from exc
        if row["VERI3"] == NAN:
            expected_direction = NAN
        else:
            value = parse_decimal(row["VERI3"])
            expected_direction = "up" if value > 0 else "down" if value < 0 else "stabil"
        if row["VERI4"] != expected_direction:
            raise DashboardError("INVALID_VALUE", "CSV yön değeri yüzde işaretiyle eşleşmiyor")
    if len(timestamps) != 1:
        raise DashboardError("FILE_WRITE_ERROR", "Geçici CSV timestamp değerleri farklı")


def write_snapshot(path: Path, rows: list[dict[str, str]], settings: Settings, mode: str) -> None:
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        _check_destination(path)
        timestamp = datetime.now(settings.timezone).strftime("%d/%m/%Y %H:%M")
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8-sig", newline="", prefix=".data-", suffix=".tmp", dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            writer = csv.DictWriter(handle, fieldnames=DATA_COLUMNS)
            writer.writeheader()
            writer.writerows({**row, "INSERT_TIMESTAMP": timestamp} for row in rows)
            handle.flush()
            os.fsync(handle.fileno())
        validate_snapshot(temporary, settings, mode)
        # Never unlink the previous successful snapshot. Failure preserves it.
        os.replace(temporary, path)
    except OSError as exc:
        raise DashboardError("FILE_WRITE_ERROR", f"Data Output yazılamadı: {path}: {exc}") from exc
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
