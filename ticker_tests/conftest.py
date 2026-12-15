"""All collector/publisher inputs are synthetic and confined to tmp_path."""

import csv
import io
import uuid
from pathlib import Path

import pytest

from matriks.storage import append_operational, file_lock
from ticker.contract import COLUMNS
from ticker.publisher import Paths, confirm_snapshot

PROJECT = Path(__file__).resolve().parents[1]
STAMP = "20/11/2026 12:34"


def csv_bytes(rows=None):
    if rows is None:
        rows = [
            [STAMP, "borsa", "altbar", "5", "BIST 100", "11000.00", "0.00", "stable"],
            [STAMP, "doviz", "altbar", "1", "USD", "42.1250", "0.25", "up"],
            [STAMP, "borsa", "altbar", "6", "TTKOM", "50.25", "-0.74", "down"],
        ]
    text = io.StringIO(newline="")
    writer = csv.writer(text)
    writer.writerow(COLUMNS)
    writer.writerows(rows)
    return text.getvalue().encode("utf-8-sig")


def commit(paths, data=None):
    data = csv_bytes() if data is None else data
    paths.source_directory.mkdir(parents=True, exist_ok=True)
    with file_lock(paths.source_directory / ".run.lock"):
        paths.source.write_bytes(data)
        record = dict(execution_timestamp=STAMP, run_id=str(uuid.uuid4()), mode="LIVE", status="success",
                      source_results="SYNTHETIC TEST", retry_count=0, duration_ms=20,
                      required_count=len(list(csv.reader(io.StringIO(data.decode("utf-8-sig")))))-1,
                      valid_count=len(list(csv.reader(io.StringIO(data.decode("utf-8-sig")))))-1,
                      output_code="OK", error_message="")
        append_operational(paths.audit, record)
        confirm_snapshot(paths, paths.source, record)
    return record


@pytest.fixture
def paths(tmp_path):
    return Paths(tmp_path / "source", tmp_path / "web", tmp_path / "state", tmp_path / "logs")


@pytest.fixture(autouse=True)
def no_vendor_http(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Otomatik testte gerçek Matriks HTTP isteği yasaktır")
    monkeypatch.setattr("matriks.matriks_client.urlopen", forbidden)
