"""Offline regression of the current LIVE collector and its opt-in observer."""

from decimal import Decimal
from xml.etree.ElementTree import Element, SubElement, tostring

import pytest

from matriks import collector as main
from matriks.config import load_output_paths, load_settings, read_ini
from matriks.errors import DashboardError
from matriks.matriks_client import SourceResult
from matriks.processor import DATA_COLUMNS, direction, reciprocal
from matriks.storage import file_lock
from ticker import publisher
from ticker.contract import COLUMNS, validate
from conftest import PROJECT


@pytest.fixture
def collector(tmp_path, monkeypatch):
    parser = read_ini(PROJECT / "config.txt")
    for name in parser.sections():
        if name.startswith("INDICATOR:"):
            parser[name]["url"] = "https://fixtures.invalid/quotes.xml"
            for key in ("min_value", "max_value", "max_daily_change_percent", "max_jump_percent"):
                parser[name][key] = ""
    config = tmp_path / "config.txt"
    with config.open("w", encoding="utf-8") as handle:
        parser.write(handle)
    settings = load_settings(parser, tmp_path, load_output_paths(parser, tmp_path))
    quotes = Element("dataveri")
    for index, indicator in enumerate(settings.indicators):
        entry = SubElement(quotes, "data")
        SubElement(entry, indicator.symbol_field).text = indicator.symbol
        SubElement(entry, indicator.value_field).text = "2.0" if indicator.transform == "reciprocal" else str(10 + index)
        SubElement(entry, indicator.change_field).text = "25" if indicator.transform == "reciprocal" else "0.25"
    payload = [tostring(quotes)]
    def fetch(url, *_):
        return SourceResult(payload[0], dict(url=url, http_status=200, output_code="OK", retry_count=0))
    monkeypatch.setattr(main, "fetch_url", fetch)
    paths = publisher.Paths(tmp_path / "output", tmp_path / "web", tmp_path / "state", tmp_path / "logs")
    return config, paths, payload


def test_default_collector_and_contract_unchanged(collector):
    config, paths, _ = collector
    result = main.run(config)
    assert result["status"] == "success" and result["output_code"] == "OK"
    assert COLUMNS == DATA_COLUMNS
    rows = validate(paths.source.read_bytes()).rows
    assert len(rows) == result["valid_count"] == 7
    assert not paths.receipt.exists()  # Default entrypoint remains unchanged.
    inverse = next(row for row in rows if row["VERI1"] == "USD/EUR")
    assert inverse["VERI2"] == "0.5000" and inverse["VERI3"] == "-20.0000"


def test_observer_runs_after_audit_under_producer_lock(collector):
    config, paths, _ = collector
    def observe(source, record):
        assert record["run_id"].encode() in paths.audit.read_bytes()
        with pytest.raises(DashboardError, match="kilidi"):
            with file_lock(paths.source_directory / ".run.lock"):
                pass
        publisher.confirm_snapshot(paths, source, record)
    assert main.run(config, on_committed=observe)["status"] == "success"
    assert publisher.run(paths)["status"] == "published"


def test_observer_failure_does_not_rollback_success(collector):
    config, paths, _ = collector
    def fail(*_):
        raise OSError("synthetic receipt write denial")
    result = main.run(config, on_committed=fail)
    assert result["status"] == "success" and paths.source.exists()
    assert result["run_id"].encode() in paths.audit.read_bytes()
    assert publisher.run(paths)["status"] == "error"


def test_failed_collection_keeps_csv_and_does_not_call_observer(collector):
    config, paths, payload = collector
    assert main.run(config)["status"] == "success"
    old = paths.source.read_bytes()
    payload[0] = b"<html>not XML data</html>"
    observed = []
    assert main.run(config, on_committed=lambda *_: observed.append(True))["status"] == "failed"
    assert paths.source.read_bytes() == old and not observed


def test_failed_success_audit_rolls_back_and_never_confirms(collector, monkeypatch):
    config, paths, _ = collector
    assert main.run(config)["status"] == "success"
    old = paths.source.read_bytes()
    original = main.append_operational
    def fail_success(path, record):
        if record["status"] == "success":
            raise PermissionError("synthetic audit failure")
        original(path, record)
    monkeypatch.setattr(main, "append_operational", fail_success)
    observed = []
    assert main.run(config, on_committed=lambda *_: observed.append(True))["status"] == "failed"
    assert paths.source.read_bytes() == old and not observed


def test_math_and_direction_regression():
    assert reciprocal(Decimal("2"), Decimal("25")) == (Decimal("0.5"), Decimal("-20"))
    assert [direction(Decimal(v)) for v in ["1", "-1", "0"]] == ["up", "down", "stable"]


def test_invalid_ticker_configuration_never_stops_collection(collector, monkeypatch, tmp_path, capsys):
    import json
    import sys
    from ticker import collect
    config, paths, _ = collector
    monkeypatch.setattr(sys, "argv", ["ticker.collect", "--config", str(config), "--publisher-config", str(tmp_path / "missing.json")])
    assert collect.main() == 1  # Distinguish missing receipt from collector success.
    result = json.loads(capsys.readouterr().out)
    assert result["collector"]["status"] == "success"
    assert result["ticker_receipt"] == "not_confirmed" and paths.source.exists()
