"""Single LIVE run for Windows Task Scheduler."""

import csv
import hashlib
import json
import sys
import time
import uuid
from collections.abc import Callable
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import private_path, load_output_paths, load_settings, read_ini
from .errors import DashboardError
from .client import Client
from .definitions import definitions
from .processor import process_data
from .storage import append_operational, file_lock, prepare_operational, read_previous_values, write_snapshot
from .snapshot import parse_snapshot

ROOT = Path(__file__).resolve().parents[1]


def collect(settings, details, previous):
    client = Client(settings, details)
    symbols = definitions(client)
    codes = [item.symbol for item in settings.indicators if item.symbol in symbols]
    if not codes:
        raise DashboardError("DEFINITION_ERROR", "Geçerli sembol yok")
    data = client.snapshot(codes)
    quotes = parse_snapshot(data, settings.indicators, details)
    details["row_times"] = {str(item.sira): quotes[item.symbol].timestamp
                            for item in settings.indicators if item.symbol in quotes}
    return process_data(settings, quotes, previous)


def run(
    config_path: Path = ROOT / "config.txt",
    *, on_committed: Callable[[Path, dict], None] | None = None,
) -> dict:
    start = time.perf_counter()
    config_path = config_path.resolve()
    root = config_path.parent
    details = dict(provider="Forinvest", environment="UNKNOWN", json="not_attempted")
    record = {
        "execution_timestamp": datetime.now(ZoneInfo("Europe/Istanbul")).strftime("%d/%m/%Y %H:%M"),
        "run_id": str(uuid.uuid4()), "mode": "LIVE", "status": "failed",
        "source_results": "Kaynak isteği yapılmadı", "retry_count": 0, "duration_ms": 0,
        "required_count": 0, "valid_count": 0, "output_code": "INTERNAL_ERROR", "error_message": "",
    }
    audited = False

    def finish_record() -> None:
        record["retry_count"] = details.get("retries", 0)
        record["source_results"] = json.dumps(details, ensure_ascii=False, separators=(",", ":"))
        record["duration_ms"] = round((time.perf_counter() - start) * 1000)

    def audit_success() -> None:
        nonlocal audited
        details["sha256"] = hashlib.sha256(snapshot_path.read_bytes()).hexdigest()
        record.update(status="success", output_code="OK", error_message="")
        finish_record()
        append_operational(operational_path, record)
        audited = True

    with ExitStack() as stack:
        try:
            parser = read_ini(config_path)
            value = parser.get("FORINVEST", "environment", fallback="")
            if value in ("TEST", "PROD"):
                details["environment"] = value
            outputs = load_output_paths(parser, root)
            settings = load_settings(parser, root, outputs)
            stack.enter_context(file_lock(outputs.run_lock))
            other = "TEST" if settings.environment == "PROD" else "PROD"
            if (outputs.runtime / f"{other}.definitions.json").exists():
                raise DashboardError("CONFIG_ERROR", "Farklı ortamın output dizini kullanılamaz")
            operational_path = outputs.audit
            indicators = settings.indicators
            record["required_count"] = sum(item.required for item in indicators)
            prepare_operational(operational_path)
            snapshot_path = outputs.source
            previous = read_previous_values(snapshot_path) if any(i.max_jump_percent is not None for i in indicators) else {}
            processed = collect(settings, details, previous)
            record["valid_count"] = len(processed.rows)
            details["validation"] = processed.indicator_results
            if processed.errors:
                raise DashboardError(processed.errors[0].code, ", ".join(str(error) for error in processed.errors))
            # A failed audit append rolls the dashboard back to its exact previous bytes.
            write_snapshot(snapshot_path, processed.rows, settings, on_published=audit_success)
            # Optional observer runs only after the durable success audit, while
            # .run.lock is still held. Its failure must not undo an audited run.
            if on_committed is not None:
                try:
                    on_committed(snapshot_path, record.copy())
                except Exception:
                    print("Makbuz oluşturulamadı", file=sys.stderr)
        except DashboardError as exc:
            message = str(exc) if exc.code in {
                "MISSING_REQUIRED_DATA", "INVALID_VALUE", "CREDENTIAL_ERROR", "DEFINITION_ERROR",
                "AUTH_ERROR", "ACCESS_DENIED", "NO_DATA", "RATE_LIMIT", "TIMEOUT", "HTTP_ERROR",
                "TLS_ERROR", "JSON_PARSE_ERROR", "SIZE_LIMIT", "LOCKED"
            } else exc.code
            record.update(status="failed", output_code=exc.code, error_message=message)
        except (OSError, UnicodeError, csv.Error):
            record.update(status="failed", output_code="FILE_WRITE_ERROR", error_message="Dosya işlemi başarısız")
        except Exception:
            record.update(status="failed", output_code="INTERNAL_ERROR", error_message="Beklenmeyen hata")
        finally:
            if not audited:
                finish_record()
                try:
                    directory = private_path(root, "output")
                    append_operational(directory / "operation_log.csv", record)
                except (OSError, UnicodeError, csv.Error, DashboardError, RuntimeError):
                    record.update(status="failed", output_code="FILE_WRITE_ERROR",
                                  error_message="Operasyon kaydı yazılamadı")
                    print(record["error_message"], file=sys.stderr)
    return record
