"""Filesystem and publication boundaries that protect the last successful set."""

import json
import os
import ssl
from urllib.error import URLError

from conftest import PARITY_URL, read_csv, rtf_document, write_config, xml_quotes

import main


def test_audit_preflight_failure_prevents_publication(workspace, monkeypatch):
    root, config, _ = workspace
    assert main.run("test", config)["status"] == "success"
    snapshot = root / "output/test/data_output.csv"
    before = snapshot.read_bytes()

    def fail(*args):
        raise PermissionError("synthetic audit access denial")

    monkeypatch.setattr(main, "prepare_operational", fail)
    result = main.run("test", config)
    assert result["output_code"] == "FILE_WRITE_ERROR"
    assert result["data_output_updated"] == "false" and result["source_count"] == 0
    assert snapshot.read_bytes() == before
    assert len(read_csv(root / "output/test/operational.csv")) == 2


def test_hardlinked_snapshot_cannot_modify_other_environment(workspace):
    root, config, _ = workspace
    live_snapshot = root / "output/live/data_output.csv"
    test_snapshot = root / "output/test/data_output.csv"
    live_snapshot.parent.mkdir(parents=True)
    test_snapshot.parent.mkdir(parents=True)
    live_snapshot.write_bytes(b"live-hardlink-sentinel")
    os.link(live_snapshot, test_snapshot)
    result = main.run("test", config)
    assert result["output_code"] == "FILE_WRITE_ERROR"
    assert live_snapshot.read_bytes() == test_snapshot.read_bytes() == b"live-hardlink-sentinel"


def test_hardlinked_audit_cannot_append_to_other_environment(workspace):
    root, config, _ = workspace
    live_audit = root / "output/live/operational.csv"
    test_audit = root / "output/test/operational.csv"
    live_audit.parent.mkdir(parents=True)
    test_audit.parent.mkdir(parents=True)
    live_audit.write_bytes(b"live-audit-hardlink-sentinel")
    os.link(live_audit, test_audit)
    result = main.run("test", config)
    assert result["output_code"] == "FILE_WRITE_ERROR"
    assert live_audit.read_bytes() == test_audit.read_bytes() == b"live-audit-hardlink-sentinel"
    assert not (test_audit.parent / "data_output.csv").exists()


def test_test_invalid_numeric_is_not_tolerated_as_missing(workspace):
    root, config, _ = workspace
    assert main.run("test", config)["status"] == "success"
    snapshot = root / "output/test/data_output.csv"
    before = snapshot.read_bytes()
    bad = xml_quotes().replace(b"<son>10,1250</son>", b"<son>NaN</son>")
    (root / "input/test/parity.rtf").write_bytes(rtf_document(bad))
    result = main.run("test", config)
    assert result["output_code"] == "INVALID_VALUE"
    assert snapshot.read_bytes() == before


def test_optional_indicator_is_still_present_in_test(workspace):
    root, config, parser = workspace
    parser["INDICATOR:USD"]["required"] = "false"
    write_config(config, parser)
    result = main.run("test", config)
    assert result["status"] == "success" and result["required_count"] == 8
    assert len(read_csv(root / "output/test/data_output.csv")) == 9


def test_output_filename_cannot_escape_environment(workspace):
    root, config, parser = workspace
    parser["OUTPUT"]["data_filename"] = "../live/data_output.csv"
    write_config(config, parser)
    result = main.run("test", config)
    assert result["output_code"] == "CONFIG_ERROR"
    assert not (root / "output").exists()
    assert len(read_csv(root / "logs/test/operational.csv")) == 1


def test_same_source_cannot_have_conflicting_root_configuration(workspace, http_mock):
    _, config, parser = workspace
    calls, _ = http_mock
    parser["INDICATOR:USD"]["root_tag"] = "different_root"
    write_config(config, parser)
    assert main.run("live", config)["output_code"] == "CONFIG_ERROR"
    assert not calls


def test_source_byte_limit_prevents_publication(workspace, http_mock):
    root, config, parser = workspace
    _, replies = http_mock
    parser["GENERAL"]["max_source_bytes"] = "1024"
    write_config(config, parser)
    replies[PARITY_URL] = [b"x" * 1025]
    result = main.run("live", config)
    assert result["output_code"] == "INVALID_VALUE" and result["retry_count"] == 0
    assert not (root / "output/live/data_output.csv").exists()


def test_tls_certificate_error_is_not_retried(workspace, http_mock):
    _, config, _ = workspace
    calls, replies = http_mock
    replies[PARITY_URL] = [URLError(ssl.SSLCertVerificationError("synthetic certificate error"))]
    result = main.run("live", config)
    assert result["output_code"] == "HTTP_ERROR" and result["retry_count"] == 0
    assert [url for url, _ in calls].count(PARITY_URL) == 1
    assert json.loads(result["source_results"])[0]["attempts"][0]["http_status"] is None
