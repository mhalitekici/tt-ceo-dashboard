import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import PROJECT, STAMP, commit, csv_bytes
from storage import append_operational, file_lock
from ticker import publisher
from ticker.contract import InvalidSnapshot, validate


def test_publish_exact_producer_bytes_and_source_read_only(paths):
    commit(paths)
    sources = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in paths.source_directory.iterdir()}
    assert publisher.run(paths)["status"] == "published"
    assert paths.destination.read_bytes() == paths.source.read_bytes()
    for p, (data, mtime) in sources.items():
        assert (p.read_bytes(), p.stat().st_mtime_ns) == (data, mtime)
    assert not list(paths.destination.parent.glob("*.tmp"))


def test_unchanged_does_not_rewrite_web_csv(paths):
    commit(paths)
    publisher.run(paths)
    before = paths.destination.stat().st_mtime_ns
    assert publisher.run(paths)["status"] == "unchanged"
    assert paths.destination.stat().st_mtime_ns == before


def test_sort_dynamic_cpi_and_direction_is_authoritative(paths):
    rows = list(validate(csv_bytes()).rows)
    # Metadata and counts are never whitelists. CPI direction is not inferred.
    extra = [STAMP, "ekonomi", "altbar", "9", "TÜFE Aylık", "-0.100", "-0.20", "UP"]
    cells = [list(row.values()) for row in rows]
    commit(paths, csv_bytes(cells + [extra]))
    assert publisher.run(paths)["row_count"] == 4
    snapshot = validate(paths.destination.read_bytes())
    assert [int(r["SIRA"]) for r in snapshot.rows] == [1, 5, 6, 9]
    assert snapshot.rows[-1]["VERI1"] == "TÜFE Aylık"
    assert snapshot.rows[-1]["VERI4"] == "UP"


@pytest.mark.parametrize("mutate", [
    lambda b: b[:-5],
    lambda b: b.replace(b"VERI4", b"WRONG"),
    lambda b: b.replace(b"42.1250", b"NaN"),
    lambda b: b.replace(b"42.1250", b"Infinity"),
    lambda b: b.replace(b",up", b",bad"),
    lambda b: b.replace(b",1,USD", b",5,USD"),
    lambda b: b.replace(b"20/11/2026", b"31/02/2026"),
    lambda b: b.replace(b",USD,", b",,", 1),
    lambda b: b.replace(b",USD,", b',U"SD,', 1),
    lambda b: b.replace(b"20/11/2026", b"21/11/2026", 1),
    lambda b: b"\xef\xbb\xbf" + b.split(b"\n")[0][3:] + b"\n",
])
def test_invalid_source_preserves_last_good(paths, mutate):
    commit(paths)
    publisher.run(paths)
    before = paths.destination.read_bytes()
    paths.source.write_bytes(mutate(paths.source.read_bytes()))
    assert publisher.run(paths)["status"] == "error"
    assert paths.destination.read_bytes() == before


def test_unreadable_source_preserves_last_good(paths, monkeypatch):
    commit(paths)
    publisher.run(paths)
    before = paths.destination.read_bytes()
    read = publisher.read_bounded
    def denied(path, *args):
        if path == paths.source:
            raise PermissionError("synthetic source read denial")
        return read(path, *args)
    monkeypatch.setattr(publisher, "read_bounded", denied)
    monkeypatch.setattr(publisher.time, "sleep", lambda _: None)
    assert publisher.run(paths)["status"] == "error"
    assert paths.destination.read_bytes() == before


def test_same_minute_crash_window_rejected_by_hash(paths):
    commit(paths)
    publisher.run(paths)
    previous = paths.destination.read_bytes()
    # Simulates death after os.replace but before success audit/receipt.
    paths.source.write_bytes(previous.replace(b"42.1250", b"43.1250"))
    result = publisher.run(paths)
    assert result["status"] == "error" and "makbuz" in result["message"]
    assert paths.destination.read_bytes() == previous


def test_receipt_without_success_audit_rejected(paths):
    commit(paths)
    paths.audit.write_bytes(paths.audit.read_bytes().replace(b",success,", b",failed,"))
    assert publisher.run(paths)["status"] == "error"
    assert not paths.destination.exists()


def test_receipt_required_no_timestamp_heuristic(paths):
    commit(paths)
    paths.receipt.unlink()
    assert publisher.run(paths)["status"] == "error"
    assert not paths.destination.exists()


@pytest.mark.parametrize("data", [b"[]", b"null", b"{}", b"broken JSON"])
def test_malformed_receipt_logged_and_last_good_preserved(paths, data):
    commit(paths)
    publisher.run(paths)
    previous = paths.destination.read_bytes()
    paths.receipt.write_bytes(data)
    assert publisher.run(paths)["status"] == "error"
    assert paths.destination.read_bytes() == previous
    assert json.loads((paths.log_directory / "publisher.jsonl").read_text(encoding="utf-8").splitlines()[-1])["status"] == "error"


def test_valid_quoted_unicode_names(paths):
    data = csv_bytes([[STAMP, "ekonomi", "altbar", "1", 'TÜFE, "Aylık"', "2.25", "0.00", "stable"]])
    commit(paths, data)
    assert publisher.run(paths)["status"] == "published"
    assert validate(paths.destination.read_bytes()).rows[0]["VERI1"] == 'TÜFE, "Aylık"'


def test_partial_audit_rejected(paths):
    commit(paths)
    with paths.audit.open("ab") as handle:
        handle.write(b"incomplete")
    assert publisher.run(paths)["status"] == "error"


def test_later_failed_run_does_not_hide_audited_snapshot(paths):
    record = commit(paths)
    record.update(run_id="failed-contender", status="failed", output_code="LOCKED")
    append_operational(paths.audit, record)
    assert publisher.run(paths)["status"] == "published"


@pytest.mark.parametrize("which", ["publisher", "producer", "audit"])
def test_cross_process_os_lock_contention(paths, which):
    commit(paths)
    lock = {"publisher": paths.state_directory / "publisher.lock",
            "producer": paths.source_directory / ".run.lock", "audit": paths.audit.with_suffix(".csv.lock")}[which]
    code = "import sys; from pathlib import Path; from storage import file_lock; from ticker.publisher import Paths,run; import json; print(json.dumps(run(Paths(*(Path(p) for p in sys.argv[1:])))))"
    with file_lock(lock):
        process = subprocess.run([sys.executable, "-B", "-c", code, *map(str, (paths.source_directory, paths.web_root, paths.state_directory, paths.log_directory))],
                                 cwd=PROJECT, capture_output=True, text=True, encoding="utf-8", timeout=20)
    assert process.returncode == 0, process.stderr
    assert json.loads(process.stdout)["status"] == "skipped"
    assert not paths.destination.exists()
    assert publisher.run(paths)["status"] == "published"


def test_windows_sharing_retry_and_exhaustion_preserve_publication(paths, monkeypatch):
    commit(paths)
    publisher.run(paths)
    old = paths.destination.read_bytes()
    commit(paths, old.replace(b"42.1250", b"44.1250"))
    real_replace = os.replace
    calls = []
    def locked_then_ok(src, dst):
        calls.append((Path(src), Path(dst)))
        if len(calls) < 3:
            error = PermissionError("synthetic Windows sharing violation")
            error.winerror = 32
            raise error
        return real_replace(src, dst)
    monkeypatch.setattr(publisher.os, "replace", locked_then_ok)
    monkeypatch.setattr(publisher.time, "sleep", lambda _: None)
    assert publisher.run(paths)["status"] == "published" and len(calls) == 3
    assert all(src.parent == dst.parent for src, dst in calls)
    new = paths.destination.read_bytes()
    commit(paths, new.replace(b"44.1250", b"45.1250"))
    calls.clear()
    def always_locked(*args):
        calls.append(args)
        raise PermissionError("synthetic permanent sharing violation")
    monkeypatch.setattr(publisher.os, "replace", always_locked)
    assert publisher.run(paths)["status"] == "error" and len(calls) == 4
    assert paths.destination.read_bytes() == new
    assert not list(paths.destination.parent.glob("*.tmp"))


def test_temporary_validation_failure_preserves_destination(paths, monkeypatch):
    commit(paths)
    publisher.run(paths)
    old = paths.destination.read_bytes()
    commit(paths, old.replace(b"42.1250", b"45.1250"))
    real_validate = publisher.validate
    calls = 0
    def fail_temp(data):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise InvalidSnapshot("synthetic temporary file failure")
        return real_validate(data)
    monkeypatch.setattr(publisher, "validate", fail_temp)
    assert publisher.run(paths)["status"] == "error"
    assert paths.destination.read_bytes() == old


def test_destination_hardlink_rejected(paths, tmp_path):
    commit(paths)
    paths.destination.parent.mkdir(parents=True)
    other = tmp_path / "unrelated.txt"
    other.write_bytes(b"sentinel")
    os.link(other, paths.destination)
    assert publisher.run(paths)["status"] == "error"
    assert other.read_bytes() == b"sentinel"


def test_no_source_lock_creation(paths):
    assert publisher.run(paths)["status"] == "error"
    assert not paths.source_directory.exists()


@pytest.mark.skipif(os.name != "nt", reason="Gerçek Windows paylaşım kuralı")
def test_actual_windows_destination_sharing_violation(paths, monkeypatch):
    import ctypes
    from ctypes import wintypes
    commit(paths)
    publisher.run(paths)
    old = paths.destination.read_bytes()
    commit(paths, old.replace(b"42.1250", b"46.1250"))
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                  wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    # IIS/AV-like reader permits reads but not replacement (FILE_SHARE_DELETE).
    handle = kernel.CreateFileW(str(paths.destination), 0x80000000, 1, None, 3, 0x80, None)
    assert handle != wintypes.HANDLE(-1).value
    monkeypatch.setattr(publisher.time, "sleep", lambda _: None)
    try:
        assert publisher.run(paths)["status"] == "error"
        assert paths.destination.read_bytes() == old
    finally:
        kernel.CloseHandle(handle)
    assert publisher.run(paths)["status"] == "published"


def test_unsafe_web_root_rejected(tmp_path):
    config = tmp_path / "publisher.json"
    config.write_text(json.dumps(dict(source_directory="output", web_root=".", state_directory="state", log_directory="logs")))
    with pytest.raises(ValueError):
        publisher.load_paths(config)
