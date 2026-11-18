"""Handover fault scenarios use synthetic sources and temporary outputs only."""

import json
from urllib.error import HTTPError

import pytest
from conftest import PARITY_URL, read_csv, write_config, xml_quotes

import main


@pytest.mark.parametrize("url", ["not-a-url", "ftp://fixtures.invalid/feed", "https://"])
def test_02_invalid_xml_url_is_audited_before_http(workspace, http_mock, url):
    root, config, parser = workspace
    calls, _ = http_mock
    parser["INDICATOR:USD"]["url"] = url
    write_config(config, parser)
    result = main.run("live", config)
    assert result["output_code"] == "CONFIG_ERROR" and not calls
    audit = read_csv(root / "output/live/operational.csv")
    assert len(audit) == 1 and audit[0]["output_code"] == "CONFIG_ERROR"
    assert not (root / "output/live/data_output.csv").exists()


@pytest.mark.parametrize("status,retries", [(404, 0), (500, 3)], ids=["TEST-03", "TEST-04"])
def test_03_04_http_status_preserves_success(workspace, http_mock, status, retries):
    root, config, _ = workspace
    calls, replies = http_mock
    assert main.run("live", config)["status"] == "success"
    snapshot = root / "output/live/data_output.csv"
    audit_path = snapshot.parent / "operational.csv"
    before, history = snapshot.read_bytes(), audit_path.read_bytes()
    calls.clear()
    replies[PARITY_URL] = [HTTPError(PARITY_URL, status, "synthetic error", {}, None)]
    result = main.run("live", config)
    assert result["status"] == "fail" and result["output_code"] == "HTTP_ERROR"
    assert result["retry_count"] == retries
    assert [url for url, _ in calls].count(PARITY_URL) == retries + 1
    assert json.loads(result["source_results"])[0]["http_status"] == status
    assert snapshot.read_bytes() == before
    assert audit_path.read_bytes().startswith(history)
    assert len(read_csv(audit_path)) == 2


@pytest.mark.parametrize(
    "deleted", [("data_output.csv",), ("operational.csv",), ("data_output.csv", "operational.csv")],
    ids=["TEST-11", "TEST-12", "TEST-13"],
)
@pytest.mark.parametrize("successful_fetch", [True, False], ids=["success", "failure"])
def test_11_12_13_deleted_csv_recovery(workspace, http_mock, deleted, successful_fetch):
    root, config, _ = workspace
    _, replies = http_mock
    assert main.run("live", config)["status"] == "success"
    directory = root / "output/live"
    snapshot, audit = directory / "data_output.csv", directory / "operational.csv"
    before, history = snapshot.read_bytes(), audit.read_bytes()
    first_run_id = read_csv(audit)[0]["run_id"]
    for name in deleted:
        (directory / name).unlink()  # workspace is pytest's tmp_path, never real output/live.
    if not successful_fetch:
        replies[PARITY_URL] = [b"<broken"]
    result = main.run("live", config)
    assert result["status"] == ("success" if successful_fetch else "fail")
    assert result["output_code"] == ("OK" if successful_fetch else "XML_PARSE_ERROR")
    assert result["data_output_updated"] == str(successful_fetch).lower()
    rows = read_csv(audit)
    if "operational.csv" in deleted:
        assert len(rows) == 1 and rows[0]["run_id"] != first_run_id
    else:
        assert len(rows) == 2 and audit.read_bytes().startswith(history)
    assert rows[-1]["run_id"] == result["run_id"]
    if successful_fetch:
        assert len(read_csv(snapshot)) == 9
    elif "data_output.csv" in deleted:
        assert not snapshot.exists()  # No placeholder or fabricated financial set.
    else:
        assert snapshot.read_bytes() == before


def test_14_snapshot_permission_denied_is_audited(workspace, http_mock, monkeypatch):
    root, config, _ = workspace
    assert main.run("live", config)["status"] == "success"
    snapshot = root / "output/live/data_output.csv"
    before = snapshot.read_bytes()

    def denied(*args):
        raise PermissionError("synthetic snapshot permission denied")

    monkeypatch.setattr("storage.os.replace", denied)
    result = main.run("live", config)
    assert result["output_code"] == "FILE_WRITE_ERROR"
    assert result["status"] == "fail" and result["data_output_updated"] == "false"
    assert snapshot.read_bytes() == before
    assert len(read_csv(snapshot.parent / "operational.csv")) == 2
    assert not list(snapshot.parent.glob(".data-*.tmp"))


def test_14_audit_permission_denied_reports_stderr_and_keeps_history(workspace, http_mock, monkeypatch, capsys):
    root, config, _ = workspace
    assert main.run("live", config)["status"] == "success"
    snapshot = root / "output/live/data_output.csv"
    audit = snapshot.parent / "operational.csv"
    before, history = snapshot.read_bytes(), audit.read_bytes()

    def denied(*args):
        raise PermissionError("synthetic audit permission denied")

    monkeypatch.setattr(main, "prepare_operational", denied)
    monkeypatch.setattr(main, "append_operational", denied)
    result = main.run("live", config)
    assert result["output_code"] == "FILE_WRITE_ERROR"
    assert result["status"] == "fail" and result["data_output_updated"] == "false"
    assert result["source_count"] == 0
    assert "Operational kaydı yazılamadı" in capsys.readouterr().err
    assert snapshot.read_bytes() == before and audit.read_bytes() == history


def test_20_missing_output_directory_is_created(workspace, http_mock):
    root, config, _ = workspace
    assert not (root / "output").exists()
    result = main.run("live", config)
    assert result["status"] == "success"
    assert len(read_csv(root / "output/live/data_output.csv")) == 9
    assert len(read_csv(root / "output/live/operational.csv")) == 1
    assert not (root / "output/test").exists()


@pytest.mark.parametrize("content", ["not an INI file", "[OUTPUT]\ntest_directory = output/test\n"])
def test_21_malformed_or_incomplete_config_has_safe_audit(workspace, http_mock, content):
    root, config, _ = workspace
    calls, _ = http_mock
    config.write_text(content, encoding="utf-8")
    result = main.run("live", config)
    assert result["output_code"] == "CONFIG_ERROR" and not calls
    assert len(read_csv(root / "logs/live/operational.csv")) == 1
    assert not (root / "output").exists()


def test_22_live_history_survives_success_failure_success(workspace, http_mock):
    root, config, _ = workspace
    _, replies = http_mock
    results = [main.run("live", config)]
    audit = root / "output/live/operational.csv"
    prefix = audit.read_bytes()
    replies[PARITY_URL] = [b"<broken"]
    results.append(main.run("live", config))
    assert audit.read_bytes().startswith(prefix)
    prefix = audit.read_bytes()
    replies[PARITY_URL] = [xml_quotes()]
    results.append(main.run("live", config))
    rows = read_csv(audit)
    assert audit.read_bytes().startswith(prefix)
    assert [row["status"] for row in rows] == ["success", "fail", "success"]
    assert [row["run_id"] for row in rows] == [result["run_id"] for result in results]
    assert len(read_csv(audit.parent / "data_output.csv")) == 9
