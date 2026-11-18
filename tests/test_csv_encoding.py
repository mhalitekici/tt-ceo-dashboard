"""CSV-only output, Unicode compatibility and append-only audit history."""

import codecs
import csv
import re

from conftest import read_csv

import main
from storage import OPERATIONAL_COLUMNS


def test_csv_bom_unicode_timestamp_and_no_repeated_bom(workspace):
    root, config, _ = workspace
    first = main.run("test", config)
    assert first["status"] == "success"
    assert re.fullmatch(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}", first["execution_timestamp"])
    audit = root / "output/test/operational.csv"
    before = audit.read_bytes()
    assert before.startswith(codecs.BOM_UTF8)
    assert main.run("test", config)["status"] == "success"
    assert audit.read_bytes().startswith(before)
    assert audit.read_bytes().count(codecs.BOM_UTF8) == 1
    snapshot = root / "output/test/data_output.csv"
    assert snapshot.read_bytes().startswith(codecs.BOM_UTF8)
    rows = read_csv(snapshot)
    assert rows[7]["VERI1"] == "TÜFE Yıllık"
    assert rows[8]["VERI1"] == "TÜFE Aylık"
    assert len(read_csv(audit)) == 2


def test_only_csv_output_is_generated_and_direction_text_is_preserved(workspace):
    root, config, _ = workspace
    assert main.run("test", config)["status"] == "success"
    directory = root / "output/test"
    rows = read_csv(directory / "data_output.csv")
    assert len(rows) == 9 and len(rows[0]) == 8
    assert {"up", "down", "stabil"} <= {row["VERI4"] for row in rows}
    assert not list(root.rglob("*.xlsx"))
    assert {path.name for path in directory.glob("*.csv")} == {"data_output.csv", "operational.csv"}


def test_legacy_audit_bytes_remain_unchanged_with_new_formatted_dates(workspace):
    root, config, _ = workspace
    audit = root / "output/test/operational.csv"
    audit.parent.mkdir(parents=True)
    legacy = dict.fromkeys(OPERATIONAL_COLUMNS, "")
    legacy.update(execution_timestamp="2026-11-04T09:05:33+03:00", run_id="legacy",
                  mode="test", status="fail", error_message="Türkçe: çğıöşü ÇĞİÖŞÜ")
    with audit.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, OPERATIONAL_COLUMNS)
        writer.writeheader()
        writer.writerow(legacy)
    original = audit.read_bytes()
    result = main.run("test", config)
    assert result["status"] == "success"
    assert audit.read_bytes().startswith(original)
    assert not audit.read_bytes().startswith(codecs.BOM_UTF8)
    rows = read_csv(audit)
    assert rows[0] == legacy
    assert rows[1]["execution_timestamp"] == result["execution_timestamp"]
    assert re.fullmatch(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}", rows[1]["execution_timestamp"])
    assert not list(root.rglob("*.xlsx"))
