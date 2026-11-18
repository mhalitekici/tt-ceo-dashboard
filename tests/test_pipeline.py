import json
import re
import subprocess
import sys
from datetime import datetime, timedelta
from urllib.error import HTTPError, URLError
from zoneinfo import ZoneInfo

import pytest
from conftest import (
    BIST_URL,
    PARITY_URL,
    PROJECT,
    SYNTHETIC_QUOTES,
    read_csv,
    rtf_document,
    write_config,
    xml_quotes,
)

import main
from errors import DashboardError
from processor import DATA_COLUMNS
from storage import OPERATIONAL_COLUMNS, file_lock


def test_test_mode_end_to_end_without_any_http(workspace, monkeypatch):
    root, config, _ = workspace
    def forbidden(*args, **kwargs):
        pytest.fail("TEST modu HTTP çağırdı")
    monkeypatch.setattr("matriks_client.urlopen", forbidden)
    result = main.run("test", config)
    assert result["status"] == "success"
    assert result["valid_count"] == result["required_count"] == 9
    assert result["source_count"] == 2
    rows = read_csv(root / "output/test/data_output.csv")
    assert list(rows[0]) == DATA_COLUMNS
    assert [row["VERI1"] for row in rows] == ["USD", "EUR", "USD/EUR", "GR ALTIN", "BIST 100", "TTKOM", "TCELL", "TÜFE Yıllık", "TÜFE Aylık"]
    assert [row["SIRA"] for row in rows] == list(map(str, range(1, 10)))
    assert len({row["INSERT_TIMESTAMP"] for row in rows}) == 1
    timestamp = rows[0]["INSERT_TIMESTAMP"]
    assert re.fullmatch(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}", timestamp)
    assert abs(datetime.strptime(timestamp, "%d/%m/%Y %H:%M") - datetime.now(ZoneInfo("Europe/Istanbul")).replace(tzinfo=None)) < timedelta(minutes=1)
    assert rows[2]["VERI2"] == "0.5000" and rows[2]["VERI3"] == "-20.0000"
    assert rows[4]["VERI2"] == "11000.00"
    assert rows[5]["VERI4"] == "down"  # Ignores synthetic XML's incorrect up icon.
    sources = json.loads(result["source_results"])
    assert all(source["type"] == "fixture" and source["http_status"] is None for source in sources)
    assert result["retry_count"] == 0


def test_live_success_deduplicates_fetch_and_parse(workspace, http_mock, monkeypatch):
    root, config, _ = workspace
    calls, _ = http_mock
    parsed = []
    original = main.parse_xml
    def track(*args):
        parsed.append(args[0])
        return original(*args)
    monkeypatch.setattr(main, "parse_xml", track)
    result = main.run("live", config)
    assert result["status"] == "success" and result["valid_count"] == 9
    assert len(calls) == len(parsed) == result["source_count"] == 2
    assert {url for url, _ in calls} == {PARITY_URL, BIST_URL}
    assert len(read_csv(root / "output/live/data_output.csv")) == 9


@pytest.mark.parametrize("replacement,code", [
    (None, "MISSING_REQUIRED_DATA"), ("", "MISSING_REQUIRED_DATA"), ("NaN", "INVALID_VALUE"),
    ("Infinity", "INVALID_VALUE"), ("None", "INVALID_VALUE"), ("null", "INVALID_VALUE"), ("bad", "INVALID_VALUE"),
])
def test_single_invalid_live_value_preserves_last_snapshot(workspace, http_mock, replacement, code):
    root, config, _ = workspace
    _, replies = http_mock
    first = main.run("live", config)
    assert first["status"] == "success"
    snapshot = root / "output/live/data_output.csv"
    before = snapshot.read_bytes()
    xml = xml_quotes().replace(b"<son>10,1250</son>", b"" if replacement is None else f"<son>{replacement}</son>".encode())
    replies[PARITY_URL] = [xml]
    failed = main.run("live", config)
    assert failed["status"] == "fail" and failed["output_code"] == code
    assert failed["data_output_updated"] == "false" and failed["valid_count"] == 8
    assert snapshot.read_bytes() == before
    audit = read_csv(root / "output/live/operational.csv")
    assert len(audit) == 2 and [row["status"] for row in audit] == ["success", "fail"]


def test_no_live_output_is_created_for_missing_symbol(workspace, http_mock):
    root, config, _ = workspace
    _, replies = http_mock
    replies[PARITY_URL] = [xml_quotes(SYNTHETIC_QUOTES[1:])]
    result = main.run("live", config)
    assert result["output_code"] == "MISSING_REQUIRED_DATA"
    assert not (root / "output/live/data_output.csv").exists()


def test_missing_live_change_does_not_become_zero(workspace, http_mock):
    _, config, _ = workspace
    _, replies = http_mock
    replies[PARITY_URL] = [xml_quotes().replace(b"<gunlukyuzde>0,25</gunlukyuzde>", b"")]
    result = main.run("live", config)
    assert result["output_code"] == "MISSING_REQUIRED_DATA"
    assert "VERI3" in result["missing_fields"]


def test_audit_is_one_append_per_run_and_snapshot_replaces(workspace):
    root, config, _ = workspace
    assert main.run("test", config)["status"] == "success"
    audit = root / "output/test/operational.csv"
    before = audit.read_bytes()
    xml = xml_quotes().replace(b"10,1250", b"11,1250")
    (root / "input/test/parity.rtf").write_bytes(rtf_document(xml))
    assert main.run("test", config)["status"] == "success"
    assert audit.read_bytes().startswith(before)
    assert len(read_csv(audit)) == 2
    rows = read_csv(root / "output/test/data_output.csv")
    assert len(rows) == 9 and rows[0]["VERI2"] == "11.1250"
    assert list(read_csv(audit)[0]) == OPERATIONAL_COLUMNS
    assert len({row["run_id"] for row in read_csv(audit)}) == 2


def test_missing_test_symbol_and_source_mapping_are_nan(workspace):
    root, config, parser = workspace
    parser["INDICATOR:BIST_100"]["symbol"] = "MISSING_SYNTHETIC_SYMBOL"
    parser["INDICATOR:TUFE_YILLIK"]["test_file"] = ""
    write_config(config, parser)
    result = main.run("test", config)
    assert result["status"] == "success" and result["valid_count"] == 7
    rows = read_csv(root / "output/test/data_output.csv")
    for index in (4, 7):
        assert [rows[index][key] for key in ("VERI2", "VERI3", "VERI4")] == ["NaN"] * 3


@pytest.mark.parametrize("bad,code", [
    (b"not RTF", "RTF_PARSE_ERROR"), (br"{\rtf1 <dataveri>}", "XML_PARSE_ERROR"),
    (br"{\rtf1 <dataveri/>", "RTF_PARSE_ERROR"), (None, "FILE_READ_ERROR"),
])
def test_test_system_errors_fail_and_preserve_snapshot(workspace, bad, code):
    root, config, _ = workspace
    assert main.run("test", config)["status"] == "success"
    snapshot = root / "output/test/data_output.csv"
    before = snapshot.read_bytes()
    fixture = root / "input/test/parity.rtf"
    if bad is None:
        fixture.unlink()
    else:
        fixture.write_bytes(bad)
    result = main.run("test", config)
    assert result["status"] == "fail" and result["output_code"] == code
    assert snapshot.read_bytes() == before


def test_test_nan_permission_can_be_disabled(workspace):
    _, config, parser = workspace
    parser["VALIDATION"]["test_allow_nan"] = "false"
    parser["INDICATOR:USD"]["symbol"] = "ABSENT"
    write_config(config, parser)
    assert main.run("test", config)["output_code"] == "MISSING_REQUIRED_DATA"


@pytest.mark.parametrize("mode", ["test", "live"])
def test_environment_files_are_isolated(workspace, http_mock, mode):
    root, config, _ = workspace
    other_mode = "live" if mode == "test" else "test"
    other = root / "output" / other_mode
    other.mkdir(parents=True)
    for name in ("operational.csv", "data_output.csv"):
        (other / name).write_bytes(b"opposite-environment-sentinel")
    assert main.run(mode, config)["status"] == "success"
    assert {path.name: path.read_bytes() for path in other.iterdir()} == {
        "operational.csv": b"opposite-environment-sentinel", "data_output.csv": b"opposite-environment-sentinel",
    }


def test_atomic_replace_failure_preserves_snapshot(workspace, monkeypatch):
    root, config, _ = workspace
    assert main.run("test", config)["status"] == "success"
    snapshot = root / "output/test/data_output.csv"
    before = snapshot.read_bytes()
    def fail(*args):
        raise PermissionError("synthetic sharing violation")
    monkeypatch.setattr("storage.os.replace", fail)
    result = main.run("test", config)
    assert result["output_code"] == "FILE_WRITE_ERROR" and result["data_output_updated"] == "false"
    assert snapshot.read_bytes() == before
    assert not list(snapshot.parent.glob(".data-*.tmp"))
    assert len(read_csv(snapshot.parent / "operational.csv")) == 2


def test_temp_validation_failure_preserves_snapshot(workspace, monkeypatch):
    root, config, _ = workspace
    assert main.run("test", config)["status"] == "success"
    snapshot = root / "output/test/data_output.csv"
    before = snapshot.read_bytes()
    def fail(*args):
        raise DashboardError("FILE_WRITE_ERROR", "synthetic validation failure")
    monkeypatch.setattr("storage.validate_snapshot", fail)
    assert main.run("test", config)["output_code"] == "FILE_WRITE_ERROR"
    assert snapshot.read_bytes() == before


def test_retries_count_extra_attempts_and_only_retry_failed_source(workspace, http_mock):
    _, config, _ = workspace
    calls, replies = http_mock
    replies[PARITY_URL] = [HTTPError(PARITY_URL, 503, "temporary", {}, None), TimeoutError("slow"), xml_quotes()]
    result = main.run("live", config)
    assert result["status"] == "success" and result["retry_count"] == 2
    assert [url for url, _ in calls].count(PARITY_URL) == 3
    assert [url for url, _ in calls].count(BIST_URL) == 1
    details = json.loads(result["source_results"])[0]
    assert [attempt["http_status"] for attempt in details["attempts"]] == [503, None, 200]
    assert details["retry_count"] == 2


@pytest.mark.parametrize("failure,code,retries", [
    (HTTPError(PARITY_URL, 403, "forbidden", {}, None), "HTTP_ERROR", 0),
    (HTTPError(PARITY_URL, 429, "limited", {}, None), "HTTP_ERROR", 3),
    (HTTPError(PARITY_URL, 503, "unavailable", {}, None), "HTTP_ERROR", 3),
    (TimeoutError("timeout"), "TIMEOUT", 3),
    (URLError(TimeoutError("timeout")), "TIMEOUT", 3),
    (URLError("unreachable"), "HTTP_ERROR", 3),
])
def test_http_failures_and_retry_limit(workspace, http_mock, failure, code, retries):
    root, config, _ = workspace
    calls, replies = http_mock
    replies[PARITY_URL] = [failure]
    result = main.run("live", config)
    assert result["output_code"] == code and result["status"] == "fail"
    assert result["retry_count"] == retries
    assert [url for url, _ in calls].count(PARITY_URL) == retries + 1
    assert len(read_csv(root / "output/live/operational.csv")) == 1


def test_http_200_invalid_xml_is_not_success_or_retried(workspace, http_mock):
    root, config, _ = workspace
    calls, replies = http_mock
    replies[PARITY_URL] = [b"<html>Access denied</html>"]
    result = main.run("live", config)
    assert result["output_code"] == "XML_PARSE_ERROR"
    assert result["retry_count"] == 0 and len(calls) == 2
    assert not (root / "output/live/data_output.csv").exists()
    source = json.loads(result["source_results"])[0]
    assert source["http_status"] == 200 and source["parse_status"] == "fail"


def test_new_indicator_url_and_fields_need_no_python_change(workspace, http_mock):
    root, config, parser = workspace
    calls, replies = http_mock
    new_url = "https://fixtures.invalid/new-ttkom.xml"
    parser["INDICATOR:TTKOM"].update(url=new_url, symbol="TEST_NEW_TTKOM", value_field="last", change_field="percent", root_tag="quotes", record_path="./quote", symbol_field="ticker")
    write_config(config, parser)
    replies[new_url] = [b"<quotes><quote><ticker>TEST_NEW_TTKOM</ticker><last>61,25</last><percent>-1,5</percent></quote></quotes>"]
    result = main.run("live", config)
    assert result["status"] == "success" and result["source_count"] == 3
    assert new_url in {url for url, _ in calls}
    assert read_csv(root / "output/live/data_output.csv")[5]["VERI2"] == "61.25"


def test_direct_usd_eur_mapping_is_configurable(workspace, http_mock):
    root, config, parser = workspace
    _, replies = http_mock
    parser["INDICATOR:USD_EUR"].update(symbol="TEST_USDEUR", transform="direct")
    write_config(config, parser)
    replies[PARITY_URL] = [xml_quotes().replace(b"EURUSD", b"TEST_USDEUR")]
    result = main.run("live", config)
    assert result["status"] == "success"
    row = read_csv(root / "output/live/data_output.csv")[2]
    assert row["VERI2"] == "2.0000" and row["VERI3"] == "25.0000"


@pytest.mark.parametrize("section,key,value", [
    ("INDICATOR:BIST_100", "symbol", ""), ("INDICATOR:BIST_100", "url", ""),
    ("INDICATOR:TUFE_YILLIK", "change_meaning", ""),
    ("INDICATOR:USD", "required", "not-a-boolean"), ("VALIDATION", "live_allow_nan", "true"),
    ("VALIDATION", "preserve_last_success", "false"), ("GENERAL", "timeout_seconds", "NaN"),
    ("GENERAL", "max_retries", "-1"), ("INDICATOR:USD", "transform", "unknown"),
    ("INDICATOR:USD", "url", "file:///secret"), ("INDICATOR:USD", "decimal_places", "100"),
    ("INDICATOR:USD", "sira", "2"),
])
def test_live_bad_config_is_audited_before_http(workspace, http_mock, section, key, value):
    root, config, parser = workspace
    calls, _ = http_mock
    snapshot = root / "output/live/data_output.csv"
    snapshot.parent.mkdir(parents=True)
    snapshot.write_bytes(b"last-success-sentinel")
    parser[section][key] = value
    write_config(config, parser)
    result = main.run("live", config)
    assert result["output_code"] == "CONFIG_ERROR" and not calls
    assert snapshot.read_bytes() == b"last-success-sentinel"
    assert len(read_csv(root / "output/live/operational.csv")) == 1


def test_removed_indicator_is_not_validated(workspace, http_mock):
    root, config, parser = workspace
    parser.remove_section("INDICATOR:TCELL")
    write_config(config, parser)
    result = main.run("live", config)
    assert result["status"] == "success" and result["required_count"] == 8
    rows = read_csv(root / "output/live/data_output.csv")
    assert len(rows) == 8 and "TCELL" not in {row["VERI1"] for row in rows}
    assert len(read_csv(root / "output/live/operational.csv")) == 1


def test_future_indicator_uses_same_configuration_and_keeps_required_validation(workspace, http_mock):
    root, config, parser = workspace
    parser["INDICATOR:SYNTHETIC_FUTURE"] = dict(parser["INDICATOR:USD"])
    parser["INDICATOR:SYNTHETIC_FUTURE"].update(symbol="TEST_FUTURE", sira="10", veri1="Yapay gelecek gösterge")
    write_config(config, parser)
    _, replies = http_mock
    replies[PARITY_URL] = [xml_quotes(SYNTHETIC_QUOTES + [("TEST_FUTURE", "7,5", "0")])]
    result = main.run("live", config)
    assert result["status"] == "success" and result["required_count"] == result["valid_count"] == 10
    rows = read_csv(root / "output/live/data_output.csv")
    assert len(rows) == 10 and rows[-1]["VERI1"] == "Yapay gelecek gösterge"
    parser["INDICATOR:USD"]["symbol"] = "ABSENT_REQUIRED_SYMBOL"
    write_config(config, parser)
    assert main.run("live", config)["output_code"] == "MISSING_REQUIRED_DATA"


@pytest.mark.parametrize("test_dir,live_dir", [
    ("output/same", "output/same"), ("output/area", "output/area/live"),
    ("output/live", "output/other"), ("output/other", "output/test"),
])
def test_unsafe_output_config_uses_separate_failure_audit(workspace, test_dir, live_dir):
    root, config, parser = workspace
    parser["OUTPUT"].update(test_directory=test_dir, live_directory=live_dir)
    write_config(config, parser)
    assert main.run("test", config)["output_code"] == "CONFIG_ERROR"
    assert not (root / "output").exists()
    assert len(read_csv(root / "logs/test/operational.csv")) == 1


def test_missing_config_uses_separate_failure_audit(tmp_path):
    result = main.run("live", tmp_path / "missing.txt")
    assert result["output_code"] == "CONFIG_ERROR"
    assert len(read_csv(tmp_path / "logs/live/operational.csv")) == 1


def test_existing_audit_with_wrong_schema_is_never_overwritten(workspace):
    root, config, _ = workspace
    directory = root / "output/test"
    directory.mkdir(parents=True)
    audit = directory / "operational.csv"
    audit.write_bytes(b"historical,unknown,schema\r\n1,2,3\r\n")
    before = audit.read_bytes()
    result = main.run("test", config)
    assert result["output_code"] == "FILE_WRITE_ERROR"
    assert audit.read_bytes() == before
    assert not (directory / "data_output.csv").exists()


def test_overlapping_invocation_is_audited_and_does_not_publish(workspace):
    root, config, _ = workspace
    # Real OS lock held in this process, checked from another Python process.
    with file_lock(root / ".run.lock"):
        completed = subprocess.run([sys.executable, str(PROJECT / "main.py"), "--mode", "test", "--config", str(config)], capture_output=True, text=True, encoding="utf-8", timeout=15, check=False)
    assert completed.returncode == 1
    result = json.loads(completed.stdout)
    assert result["output_code"] == "LOCKED"
    assert len(read_csv(root / "output/test/operational.csv")) == 1
    assert not (root / "output/test/data_output.csv").exists()
    assert main.run("test", config)["status"] == "success"  # No stale lock.


def test_configurable_metadata_order_precision_and_csv_quoting(workspace):
    root, config, parser = workspace
    parser["INDICATOR:USD"].update(tip="doviz,spot", yerlesim="ustbar", veri1='Dolar "TRY"', sira="9", decimal_places="2")
    parser["INDICATOR:TUFE_AYLIK"]["sira"] = "1"
    write_config(config, parser)
    result = main.run("test", config)
    assert result["status"] == "success"
    rows = read_csv(root / "output/test/data_output.csv")
    assert rows[-1]["VERI1"] == 'Dolar "TRY"'
    assert rows[-1]["TIP"] == "doviz,spot" and rows[-1]["YERLESIM"] == "ustbar"
    assert rows[-1]["VERI2"] == "10.13"


def test_unchanged_market_and_valid_zero_are_successful(workspace, http_mock):
    root, config, _ = workspace
    _, replies = http_mock
    replies[PARITY_URL] = [xml_quotes().replace(b"<son>10,1250</son>", b"<son>0</son>").replace(b"<gunlukyuzde>0,25</gunlukyuzde>", b"<gunlukyuzde>0</gunlukyuzde>")]
    for _ in range(2):
        assert main.run("live", config)["status"] == "success"
    row = read_csv(root / "output/live/data_output.csv")[0]
    assert row["VERI2"] == "0.0000" and row["VERI4"] == "stabil"


def test_real_vendor_fixtures_if_supplied(tmp_path, request):
    if not request.config.getoption("--vendor-fixtures"):
        pytest.skip("Gerçek vendor dosyası testi isteğe bağlıdır; --vendor-fixtures verilmedi")
    originals = [PROJECT / "input/test/parite(1).rtf", PROJECT / "input/test/bist(1).rtf"]
    if not all(path.is_file() for path in originals):
        pytest.skip("Gerçek Matriks RTF örnekleri sağlanmadı; üretici verisi testi yapılmadı")
    parser = main.read_ini(PROJECT / "conf.txt")
    for section in parser.sections():
        if section.startswith("INDICATOR:") and parser[section].get("test_file"):
            parser[section]["test_file"] = str((PROJECT / parser[section]["test_file"]).resolve())
    config = tmp_path / "conf.txt"
    write_config(config, parser)
    result = main.run("test", config)
    assert result["status"] == "success"
    rows = read_csv(tmp_path / "output/test/data_output.csv")
    assert len(rows) == sum(section.startswith("INDICATOR:") for section in parser.sections())
    assert all(row["VERI2"] != "NaN" for row in rows if row["VERI1"] in {"USD", "EUR", "USD/EUR", "GR ALTIN", "TTKOM", "TCELL"})
