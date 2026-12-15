"""Single LIVE run for Windows Task Scheduler."""

import argparse
import csv
import json
import logging
import sys
import time
import uuid
from collections.abc import Callable
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from .config import OutputPaths, load_output_paths, load_settings, read_ini
from .errors import DashboardError
from .matriks_client import fetch_url
from .processor import process_data
from .storage import append_operational, file_lock, prepare_operational, read_previous_values, write_snapshot
from .xml_parser import parse_xml

ROOT = Path(__file__).resolve().parents[1]


def _make_logger(run_id: str) -> logging.Logger:
    logger = logging.getLogger(f"dashboard.{run_id}")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter(f"run_id={run_id} mode=LIVE %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return logger


def format_source_results(sources: list[dict], indicators, indicator_results: dict[str, str]) -> str:
    summaries = []
    for source in sources:
        market = parse_qs(urlsplit(source["url"]).query).get("PiyasaKod", [])
        label = f"PiyasaKod={market[0]}" if market else source["url"]
        if source["http_status"] is not None:
            http = f"HTTP {source['http_status']}"
        elif source["output_code"] == "TIMEOUT":
            http = "HTTP timeout"
        else:
            http = "HTTP bağlantı hatası"
        if source["parse_status"] == "success":
            summary = f"{label}: {http}, XML başarılı"
        elif source["parse_status"] == "failed":
            summary = f"{label}: {http}, XML hatalı ({source['error_message']})"
        else:
            summary = f"{label}: {http}, kaynak alınamadı ({source['error_message']})"
        if source["retry_count"]:
            outcome = "sonuç başarılı" if source["output_code"] == "OK" else "sonuç başarısız"
            summary += f", {source['retry_count']} yeniden deneme, {outcome}"
        for indicator in indicators:
            if indicator.url == source["url"]:
                summary += f"; {indicator.symbol} [{indicator.veri1}]: {indicator_results.get(indicator.key, 'işlenemedi')}"
        summaries.append(summary)
    return " | ".join(summaries) if summaries else "Kaynak isteği yapılmadı"


def run(
    config_path: Path = ROOT / "config.txt",
    *, on_committed: Callable[[Path, dict], None] | None = None,
) -> dict:
    start = time.perf_counter()
    config_path = config_path.resolve()
    root = config_path.parent
    outputs = OutputPaths(root / "output")
    operational_path = outputs.directory / outputs.operational_filename
    record = {
        "execution_timestamp": datetime.now(ZoneInfo("Europe/Istanbul")).strftime("%d/%m/%Y %H:%M"),
        "run_id": str(uuid.uuid4()), "mode": "LIVE", "status": "failed",
        "source_results": "Kaynak isteği yapılmadı", "retry_count": 0, "duration_ms": 0,
        "required_count": 0, "valid_count": 0, "output_code": "INTERNAL_ERROR", "error_message": "",
    }
    logger = _make_logger(record["run_id"])
    sources, indicators, indicator_results = [], (), {}
    audited = False

    def finish_record() -> None:
        record["source_results"] = format_source_results(sources, indicators, indicator_results)
        record["retry_count"] = sum(source["retry_count"] for source in sources)
        record["duration_ms"] = round((time.perf_counter() - start) * 1000)

    def audit_success() -> None:
        nonlocal audited
        record.update(status="success", output_code="OK", error_message="")
        finish_record()
        append_operational(operational_path, record)
        audited = True

    with ExitStack() as stack:
        try:
            # Validate the fixed audit directory even when config.txt cannot be read.
            if outputs.directory.is_symlink() or outputs.directory.resolve() != root / "output":
                raise DashboardError("CONFIG_ERROR", "Output dizini proje dışına yönlendirilemez")
            stack.enter_context(file_lock(outputs.directory / ".run.lock"))
            parser = read_ini(config_path)
            outputs = load_output_paths(parser, root)
            settings = load_settings(parser, root, outputs)
            indicators = settings.indicators
            record["required_count"] = sum(item.required for item in indicators)
            prepare_operational(operational_path)
            snapshot_path = outputs.directory / outputs.data_filename
            previous = read_previous_values(snapshot_path) if any(item.max_jump_percent is not None for item in indicators) else {}
            documents, source_errors = {}, {}
            unique_sources = {item.url: item.root_tag for item in indicators}
            for source, root_tag in unique_sources.items():
                result = fetch_url(source, settings, logger)
                sources.append(result.details)
                result.details["parse_status"] = "not_attempted"
                if result.error:
                    source_errors[source] = result.error
                    continue
                try:
                    document = parse_xml(result.content, root_tag)
                    # Check record structure before marking XML as successful.
                    for item in indicators:
                        if item.url == source:
                            document.record(item.symbol, item.record_path, item.symbol_field)
                    documents[source] = document
                    result.details["parse_status"] = "success"
                except DashboardError as exc:
                    source_errors[source] = exc
                    result.details.update(parse_status="failed", output_code=exc.code, error_message=str(exc))
            processed = process_data(settings, documents, previous, source_errors)
            record["valid_count"] = processed.valid_count
            indicator_results = processed.indicator_results
            if processed.errors:
                raise DashboardError(processed.errors[0].code, "; ".join(dict.fromkeys(str(error) for error in processed.errors)))
            # A failed audit append rolls the dashboard back to its exact previous bytes.
            write_snapshot(snapshot_path, processed.rows, settings, on_published=audit_success)
            # Optional observer runs only after the durable success audit, while
            # .run.lock is still held. Its failure must not undo an audited run.
            if on_committed is not None:
                try:
                    on_committed(snapshot_path, record.copy())
                except Exception:
                    logger.exception("Başarılı snapshot gözlemcisi çalışamadı")
        except DashboardError as exc:
            record.update(status="failed", output_code=exc.code, error_message=str(exc))
        except (OSError, UnicodeError, csv.Error) as exc:
            record.update(status="failed", output_code="FILE_WRITE_ERROR", error_message=str(exc))
        except Exception as exc:
            record.update(status="failed", output_code="INTERNAL_ERROR", error_message=f"{type(exc).__name__}: {exc}")
            logger.exception("Beklenmeyen uygulama hatası")
        finally:
            if not audited:
                finish_record()
                try:
                    if outputs.directory.is_symlink() or outputs.directory.resolve() != root / "output":
                        raise OSError("Güvensiz output dizinine operasyon kaydı yazılmadı")
                    append_operational(operational_path, record)
                except (OSError, UnicodeError, csv.Error, DashboardError) as exc:
                    previous_error = f"{record['output_code']} {record['error_message']}"
                    record.update(status="failed", output_code="FILE_WRITE_ERROR", error_message=f"Operasyon kaydı yazılamadı: {exc}; önceki sonuç: {previous_error}")
                    print(record["error_message"], file=sys.stderr)
            logger.info("Çalıştırma bitti status=%s code=%s duration_ms=%s error=%s", record["status"], record["output_code"], record["duration_ms"], record["error_message"])
            for handler in logger.handlers[:]:
                handler.close()
                logger.removeHandler(handler)
    return record


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Türk Telekom CEO Dashboard LIVE Matriks XML aktarımı")
    parser.add_argument("--config", type=Path, default=ROOT / "config.txt")
    arguments = parser.parse_args()
    result = run(arguments.config)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] == "success" else 1


if __name__ == "__main__":
    raise SystemExit(main())
