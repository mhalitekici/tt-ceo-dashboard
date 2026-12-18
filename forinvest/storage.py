"""OS-backed locks, append-only audit records and verified atomic snapshots."""

import csv
import errno
import os
import re
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import TextIO

from .config import Settings, private_path
from .errors import DashboardError
from .processor import DATA_COLUMNS, direction

OPERATIONAL_COLUMNS = [
    "execution_timestamp", "run_id", "mode", "status", "source_results",
    "retry_count", "duration_ms", "required_count", "valid_count",
    "output_code", "error_message",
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
                    raise DashboardError("LOCKED", f"{path.name} kilidi başka bir çalıştırma tarafından tutuluyor") from exc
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
    reader = csv.reader(handle, strict=True)
    header = next(reader, None)
    if header is None:
        csv.writer(handle).writerow(OPERATIONAL_COLUMNS)
        handle.flush()
        os.fsync(handle.fileno())
    elif header != OPERATIONAL_COLUMNS:
        raise OSError("Mevcut operation_log.csv başlığı beklenen şemayla eşleşmiyor; dosya değiştirilmedi")
    elif any(len(row) != len(OPERATIONAL_COLUMNS) for row in reader):
        raise OSError("Eksik operasyon kaydı")
    # Do not silently append onto an incomplete record after an interrupted write.
    handle.seek(0, os.SEEK_END)
    end = handle.tell()
    if end:
        handle.seek(end - 1)
        if handle.read(1) != "\n":
            raise OSError("Operasyon kaydının son satırı tamamlanmamış; dosya değiştirilmedi")


def audit_lock(path: Path) -> Path:
    return private_path(path.parent.parent, "output", ".runtime") / (path.name + ".lock")


@contextmanager
def _open_audit(path: Path) -> Iterator[TextIO]:
    _check_destination(path)
    with file_lock(audit_lock(path), 10):
        with path.open("a+", encoding="utf-8-sig", newline="") as handle:
            _check_operational(handle)
            yield handle


def prepare_operational(path: Path) -> None:
    with _open_audit(path):
        pass


def append_operational(path: Path, record: dict) -> None:
    with _open_audit(path) as handle:
        handle.seek(0, os.SEEK_END)
        end = handle.tell()
        try:
            csv.DictWriter(handle, fieldnames=OPERATIONAL_COLUMNS).writerow(record)
            handle.flush()
            os.fsync(handle.fileno())
        except Exception:
            handle.truncate(end)
            handle.flush()
            os.fsync(handle.fileno())
            raise


def parse_decimal(text: str) -> Decimal:
    """Only accept the producer's plain decimal CSV format."""
    if not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", text) or len(text) > 102:
        raise DashboardError("INVALID_VALUE", "Geçersiz CSV sayısı")
    number = Decimal(text)
    if len(number.as_tuple().digits) > 100:
        raise DashboardError("INVALID_VALUE", "CSV sayısı çok büyük")
    return number


def read_previous_values(path: Path) -> dict[str, Decimal]:
    """Read the last published prices only when jump protection is configured."""
    if not path.exists():
        return {}
    try:
        _check_destination(path)
        with path.open("rb") as raw:
            raw.seek(-1, os.SEEK_END)
            if raw.read(1) != b"\n":
                raise ValueError("Önceki CSV eksik")
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, strict=True)
            if reader.fieldnames != DATA_COLUMNS:
                raise ValueError("Önceki CSV başlığı geçersiz")
            values, orders, stamps = {}, set(), set()
            for row in reader:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError("Önceki CSV kolon sayısı geçersiz")
                name = row["VERI1"]
                value = parse_decimal(row["VERI2"])
                order = int(row["SIRA"])
                stamp = datetime.strptime(row["INSERT_TIMESTAMP"], "%d/%m/%Y %H:%M")
                stamps.add(stamp)
                if (order <= 0 or order in orders or len(stamps) > 1
                        or row["VERI4"] != direction(parse_decimal(row["VERI3"]))):
                    raise ValueError("Önceki CSV satırı geçersiz")
                orders.add(order)
                if not name or name in values or value <= 0:
                    raise ValueError(f"Önceki CSV gösterge adı/değeri geçersiz: {name}")
                values[name] = value
            if not values:
                raise ValueError("Boş önceki CSV")
            return values
    except (OSError, UnicodeError, csv.Error, ValueError, DashboardError) as exc:
        raise DashboardError("PREVIOUS_DATA_ERROR", f"Sıçrama karşılaştırması için önceki CSV okunamadı: {exc}") from exc


def validate_snapshot(path: Path, settings: Settings) -> None:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        rows = list(reader)
        if reader.fieldnames != DATA_COLUMNS or not rows:
            raise DashboardError("FILE_WRITE_ERROR", "Geçici CSV başlığı veya satır sayısı yanlış")
    names = [row["VERI1"] for row in rows]
    expected = [indicator for indicator in settings.indicators if indicator.veri1 in names]
    if len(names) != len(set(names)) or names != [item.veri1 for item in expected]:
        raise DashboardError("FILE_WRITE_ERROR", "Geçici CSV gösterge sırası/eşleştirmesi yanlış")
    if any(item.required and item.veri1 not in names for item in settings.indicators):
        raise DashboardError("MISSING_REQUIRED_DATA", "Geçici CSV zorunlu gösterge içermiyor")
    timestamps = set()
    for row, indicator in zip(rows, expected, strict=True):
        if None in row or any(value is None for value in row.values()):
            raise DashboardError("FILE_WRITE_ERROR", "Geçici CSV sütun sayısı yanlış")
        metadata = (indicator.tip, indicator.yerlesim, str(indicator.sira), indicator.veri1)
        if tuple(row[key] for key in ("TIP", "YERLESIM", "SIRA", "VERI1")) != metadata:
            raise DashboardError("FILE_WRITE_ERROR", "Geçici CSV gösterge alanları yanlış")
        timestamp = row["INSERT_TIMESTAMP"]
        try:
            if datetime.strptime(timestamp, "%d/%m/%Y %H:%M").strftime("%d/%m/%Y %H:%M") != timestamp:
                raise ValueError(timestamp)
        except ValueError as exc:
            raise DashboardError("FILE_WRITE_ERROR", "Geçici CSV timestamp formatı yanlış") from exc
        timestamps.add(timestamp)
        if "," in row["VERI2"] or "," in row["VERI3"]:
            raise DashboardError("INVALID_VALUE", "CSV ondalık ayırıcısı nokta olmalıdır")
        value, change = parse_decimal(row["VERI2"]), parse_decimal(row["VERI3"])
        if value <= 0:
            raise DashboardError("INVALID_VALUE", f"CSV {indicator.veri1}: fiyat pozitif olmalıdır")
        if row["VERI4"] != direction(change):
            raise DashboardError("INVALID_VALUE", "CSV yön değeri yüzde işaretiyle eşleşmiyor")
    if len(timestamps) != 1:
        raise DashboardError("FILE_WRITE_ERROR", "Geçici CSV timestamp değerleri farklı")


def write_snapshot(
    path: Path, rows: list[dict[str, str]], settings: Settings,
    on_published: Callable[[], None] | None = None,
) -> None:
    """Publish a verified file; undo publication if its audit cannot be appended."""
    temporary = rollback = None
    published = False
    try:
        runtime = settings.outputs.runtime
        runtime.mkdir(parents=True, exist_ok=True)
        _check_destination(path)
        timestamp = datetime.now(settings.timezone).strftime("%d/%m/%Y %H:%M")
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8-sig", newline="", prefix=".data-", suffix=".tmp", dir=runtime, delete=False) as handle:
            temporary = Path(handle.name)
            writer = csv.DictWriter(handle, fieldnames=DATA_COLUMNS)
            writer.writeheader()
            writer.writerows({**row, "INSERT_TIMESTAMP": timestamp} for row in rows)
            handle.flush()
            os.fsync(handle.fileno())
        validate_snapshot(temporary, settings)
        if on_published is not None and path.exists():
            with tempfile.NamedTemporaryFile(mode="wb", prefix=".data-rollback-", suffix=".tmp", dir=runtime, delete=False) as handle:
                rollback = Path(handle.name)
                handle.write(path.read_bytes())
                handle.flush()
                os.fsync(handle.fileno())
        os.replace(temporary, path)
        published = True
        if on_published is not None:
            on_published()
    except Exception as exc:
        if published:
            try:
                if rollback is None:
                    path.unlink()
                else:
                    os.replace(rollback, path)
            except OSError as restore_error:
                raise DashboardError("FILE_WRITE_ERROR", f"Operasyon kaydı ve önceki CSV geri yüklemesi başarısız: {exc}; {restore_error}") from restore_error
        if isinstance(exc, DashboardError):
            raise
        raise DashboardError("FILE_WRITE_ERROR", f"Dashboard CSV/operasyon kaydı yazılamadı: {exc}") from exc
    finally:
        for candidate in (temporary, rollback):
            if candidate is not None and candidate.exists():
                try:
                    candidate.unlink()
                except OSError:
                    # Cleanup must not turn an already audited publication into failure.
                    pass


def atomic_state(path: Path, data: bytes) -> None:
    """Replace small private state only after the new bytes are durable."""
    _check_destination(path)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            temp = Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if temp.read_bytes() != data:
            raise OSError("Durum doğrulanamadı")
        os.replace(temp, path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)
