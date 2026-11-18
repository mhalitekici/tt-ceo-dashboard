"""Single-run Matriks integration entry point for Windows Task Scheduler."""

import argparse
import csv
import json
import logging
import sys
import time
import uuid
from contextlib import ExitStack
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from zoneinfo import ZoneInfo

from config import load_output_paths, load_settings, read_ini
from errors import DashboardError
from matriks_client import fetch_url, read_fixture
from processor import process_data
from storage import append_operational, file_lock, prepare_operational, write_snapshot
from xml_parser import extract_xml_from_rtf, parse_xml

ROOT = Path(__file__).resolve().parent


def _make_logger(root: Path, mode: str, run_id: str) -> logging.Logger:
    directory = root / "logs" / mode
    directory.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(f"dashboard.{run_id}")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    handler = RotatingFileHandler(directory / "application.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8")
    formatter = logging.Formatter(f"%(asctime)s run_id={run_id} mode={mode} %(levelname)s %(message)s")
    formatter.converter = lambda seconds: datetime.fromtimestamp(seconds, ZoneInfo("Europe/Istanbul")).timetuple()
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    return logger


def run(mode: str, config_path: Path = ROOT / "conf.txt") -> dict:
    if mode not in {"test", "live"}:
        raise ValueError("mode test veya live olmalıdır")
    start = time.perf_counter()
    config_path = config_path.resolve()
    root = config_path.parent
    record = {
        "execution_timestamp": datetime.now(ZoneInfo("Europe/Istanbul")).strftime("%d/%m/%Y %H:%M"),
        "run_id": str(uuid.uuid4()), "mode": mode, "status": "fail", "source_results": "[]",
        "source_count": 0, "retry_count": 0, "duration_ms": 0, "required_count": 0,
        "valid_count": 0, "missing_fields": "[]", "output_code": "INTERNAL_ERROR", "error_message": "",
        "data_output_updated": "false",
    }
    # If OUTPUT itself cannot be trusted, keep the failed audit outside both environments.
    operational_path = root / "logs" / mode / "operational.csv"
    sources = []
    logger = None
    with ExitStack() as stack:
        try:
            parser = read_ini(config_path)
            outputs = load_output_paths(parser, root)
            operational_path = outputs.directory(mode) / outputs.operational_filename
            stack.enter_context(file_lock(root / ".run.lock"))
            settings = load_settings(parser, root, mode, outputs)
            record["required_count"] = sum(item.required for item in settings.indicators)
            logger = _make_logger(root, mode, record["run_id"])
            logger.info("Çalıştırma başladı config=%s interval_minutes=%s", config_path, settings.interval_minutes)
            prepare_operational(operational_path)
            documents, errors = {}, []
            unique_sources = {
                (item.test_file if mode == "test" else item.url): item.root_tag
                for item in settings.indicators
            }
            for source, root_tag in unique_sources.items():
                if not source:
                    continue  # Unconfigured source; processor handles missing values.
                result = read_fixture(source, settings.max_source_bytes) if mode == "test" else fetch_url(source, settings, logger)
                sources.append(result.details)
                if result.error:
                    errors.append(result.error)
                    result.details["parse_status"] = "not_attempted"
                    continue
                try:
                    content = extract_xml_from_rtf(result.content, logger=logger) if mode == "test" else result.content
                    documents[source] = parse_xml(content, root_tag)
                    result.details["parse_status"] = "success"
                    logger.info("Kaynak parse başarılı source=%s", source)
                except DashboardError as exc:
                    errors.append(exc)
                    result.details.update(parse_status="fail", output_code=exc.code, error_message=str(exc))
            processed = process_data(settings, mode, documents)
            record["valid_count"] = processed.valid_count
            record["missing_fields"] = json.dumps(processed.missing_fields, ensure_ascii=False)
            logger.info("Doğrulama valid=%s/%s missing=%s source_dates=%s", processed.valid_count, len(settings.indicators), processed.missing_fields, processed.source_dates)
            errors.extend(processed.errors)
            if errors:
                first = errors[0]
                raise DashboardError(first.code, "; ".join(dict.fromkeys(str(error) for error in errors)))
            write_snapshot(outputs.directory(mode) / outputs.data_filename, processed.rows, settings, mode)
            record.update(status="success", output_code="OK", data_output_updated="true")
            logger.info("Data Output atomik olarak güncellendi")
        except DashboardError as exc:
            record.update(status="fail", output_code=exc.code, error_message=str(exc))
        except OSError as exc:
            record.update(status="fail", output_code="FILE_WRITE_ERROR", error_message=str(exc))
        except Exception as exc:
            # The outer boundary still audits unexpected bugs, but never reports success.
            record.update(status="fail", output_code="INTERNAL_ERROR", error_message=f"{type(exc).__name__}: {exc}")
            if logger:
                logger.exception("Beklenmeyen uygulama hatası")
        finally:
            record["source_results"] = json.dumps(sources, ensure_ascii=False)
            record["source_count"] = len(sources)
            record["retry_count"] = sum(source["retry_count"] for source in sources)
            record["duration_ms"] = round((time.perf_counter() - start) * 1000)
            try:
                append_operational(operational_path, record)
            except (OSError, UnicodeError, csv.Error, DashboardError) as exc:
                # Disk full / denied access cannot be made into an audit row on that disk.
                record.update(status="fail", output_code="FILE_WRITE_ERROR", error_message=f"Operational kaydı yazılamadı: {exc}; önceki sonuç: {record['output_code']} {record['error_message']}")
                print(record["error_message"], file=sys.stderr)
            if logger:
                logger.info("Çalıştırma bitti status=%s code=%s updated=%s duration_ms=%s error=%s audit=%s", record["status"], record["output_code"], record["data_output_updated"], record["duration_ms"], record["error_message"], operational_path)
                for handler in logger.handlers[:]:
                    handler.close()
                    logger.removeHandler(handler)
    return record


def main() -> int:
    # Task Scheduler and redirected Windows pipes may otherwise select cp1252.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Türk Telekom CEO Dashboard Matriks XML aktarımı")
    parser.add_argument("--mode", choices=("test", "live"), required=True)
    parser.add_argument("--config", type=Path, default=ROOT / "conf.txt")
    arguments = parser.parse_args()
    result = run(arguments.mode, arguments.config)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] == "success" else 1


if __name__ == "__main__":
    raise SystemExit(main())
