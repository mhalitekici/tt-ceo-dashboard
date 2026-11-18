"""Configuration membership controls fetching, validation and snapshot rows."""

import json

import pytest
from conftest import BIST_URL, PARITY_URL, PROJECT, read_csv, rtf_document, write_config, xml_quotes

import main
from config import load_output_paths, load_settings, read_ini
from processor import DATA_COLUMNS
from xml_parser import XMLDocument


def test_current_configuration_selects_only_its_declared_indicators():
    parser = read_ini(PROJECT / "conf.txt")
    settings = load_settings(parser, PROJECT, "test", load_output_paths(parser, PROJECT))
    declared = [name.removeprefix("INDICATOR:") for name in parser.sections() if name.startswith("INDICATOR:")]
    assert {item.key for item in settings.indicators} == set(declared)
    assert len(settings.indicators) == len(declared)


@pytest.mark.parametrize("mode", ["test", "live"])
def test_remove_and_restore_eur_replaces_snapshot_and_keeps_other_environment(workspace, http_mock, mode):
    root, config, parser = workspace
    for initial_mode in ("test", "live"):
        assert main.run(initial_mode, config)["status"] == "success"
    other_mode = "live" if mode == "test" else "test"
    other_files = {name: (root / "output" / other_mode / name).read_bytes() for name in ("operational.csv", "data_output.csv")}
    directory = root / "output" / mode
    audit = directory / "operational.csv"
    history = audit.read_bytes()
    eur = dict(parser["INDICATOR:EUR"])
    parser.remove_section("INDICATOR:EUR")
    write_config(config, parser)

    removed = main.run(mode, config)
    assert removed["status"] == "success"
    assert removed["required_count"] == removed["valid_count"] == 8
    assert removed["missing_fields"] == "[]"
    rows = read_csv(directory / "data_output.csv")
    assert len(rows) == 8 and all(list(row) == DATA_COLUMNS for row in rows)
    assert "EUR" not in {row["VERI1"] for row in rows}
    assert [int(row["SIRA"]) for row in rows] == [1, 3, 4, 5, 6, 7, 8, 9]

    parser["INDICATOR:EUR"] = eur
    write_config(config, parser)
    restored = main.run(mode, config)
    assert restored["status"] == "success"
    assert restored["required_count"] == restored["valid_count"] == 9
    rows = read_csv(directory / "data_output.csv")
    assert len(rows) == 9 and rows[1]["VERI1"] == "EUR"
    assert audit.read_bytes().startswith(history)
    records = read_csv(audit)
    assert len(records) == 3 and all(row["status"] == "success" for row in records)
    assert len({row["run_id"] for row in records}) == 3
    for name, before in other_files.items():
        assert (root / "output" / other_mode / name).read_bytes() == before


def test_removed_eur_is_not_fetched_processed_or_validated(workspace, http_mock, monkeypatch):
    root, config, parser = workspace
    calls, replies = http_mock
    eur_url = "https://fixtures.invalid/eur-only.xml"
    parser["INDICATOR:EUR"]["url"] = eur_url
    write_config(config, parser)
    replies[eur_url] = [xml_quotes()]
    assert main.run("live", config)["status"] == "success"
    assert eur_url in {url for url, _ in calls}

    parser.remove_section("INDICATOR:EUR")
    write_config(config, parser)
    calls.clear()
    replies[PARITY_URL] = [xml_quotes().replace(b"<son>20,2500</son>", b"<son>NaN</son>")]
    processed_symbols = []
    original_record = XMLDocument.record

    def track_record(self, symbol, *args):
        processed_symbols.append(symbol)
        return original_record(self, symbol, *args)

    monkeypatch.setattr(XMLDocument, "record", track_record)
    result = main.run("live", config)
    assert result["status"] == "success" and result["missing_fields"] == "[]"
    assert "EURTRY" not in processed_symbols
    assert len(processed_symbols) == 8
    assert len(calls) == 2 and {url for url, _ in calls} == {PARITY_URL, BIST_URL}
    assert len(read_csv(root / "output/live/data_output.csv")) == 8


@pytest.mark.parametrize("mode", ["test", "live"])
def test_multiple_removed_indicators_leave_remaining_rows(workspace, http_mock, mode):
    root, config, parser = workspace
    removed = {"EUR", "TTKOM", "TUFE_YILLIK"}
    for key in removed:
        parser.remove_section(f"INDICATOR:{key}")
    write_config(config, parser)
    result = main.run(mode, config)
    assert result["status"] == "success" and result["required_count"] == result["valid_count"] == 6
    rows = read_csv(root / "output" / mode / "data_output.csv")
    assert len(rows) == 6 and [int(row["SIRA"]) for row in rows] == [1, 3, 4, 5, 7, 9]
    assert {row["VERI1"] for row in rows} == {"USD", "USD/EUR", "GR ALTIN", "BIST 100", "TCELL", "TÜFE Aylık"}
    assert len(read_csv(root / "output" / mode / "operational.csv")) == 1


def test_url_is_not_requested_when_all_its_indicators_are_removed(workspace, http_mock):
    root, config, parser = workspace
    calls, _ = http_mock
    for key in ("BIST_100", "TTKOM", "TCELL"):
        parser.remove_section(f"INDICATOR:{key}")
    write_config(config, parser)
    result = main.run("live", config)
    assert result["status"] == "success" and result["source_count"] == 1
    assert [url for url, _ in calls] == [PARITY_URL]
    assert len(read_csv(root / "output/live/data_output.csv")) == 6


@pytest.mark.parametrize("mode", ["test", "live"])
@pytest.mark.parametrize("required", ["true", "false"])
def test_new_indicator_is_included_regardless_of_required_flag(workspace, http_mock, mode, required):
    root, config, parser = workspace
    calls, replies = http_mock
    parser["INDICATOR:NEW_DYNAMIC"] = dict(parser["INDICATOR:USD"])
    parser["INDICATOR:NEW_DYNAMIC"].update(required=required, symbol="NEW_SYMBOL", sira="10", veri1="Yeni gösterge")
    write_config(config, parser)
    xml = xml_quotes().replace(b"</dataveri>", b"<data><sembol>NEW_SYMBOL</sembol><son>7,5</son><gunlukyuzde>-1,25</gunlukyuzde></data></dataveri>")
    replies[PARITY_URL] = [xml]
    (root / "input/test/parity.rtf").write_bytes(rtf_document(xml))
    result = main.run(mode, config)
    assert result["status"] == "success" and result["valid_count"] == 10
    assert result["required_count"] == (10 if required == "true" else 9)
    rows = read_csv(root / "output" / mode / "data_output.csv")
    assert len(rows) == 10 and list(rows[-1]) == DATA_COLUMNS
    assert rows[-1]["VERI1"] == "Yeni gösterge" and rows[-1]["VERI2"] == "7.5000"
    assert rows[-1]["VERI3"] == "-1.2500" and rows[-1]["VERI4"] == "down"
    assert result["source_count"] == 2
    if mode == "live":
        assert len(calls) == 2


@pytest.mark.parametrize("mode", ["test", "live"])
def test_only_arbitrary_indicator_name_is_supported(workspace, http_mock, mode):
    root, config, parser = workspace
    indicator = dict(parser["INDICATOR:USD"])
    for name in parser.sections():
        if name.startswith("INDICATOR:"):
            parser.remove_section(name)
    parser["INDICATOR:ARBITRARY_NAME"] = indicator
    parser["INDICATOR:ARBITRARY_NAME"].update(veri1="Tek gösterge", sira="42")
    write_config(config, parser)
    result = main.run(mode, config)
    assert result["status"] == "success" and result["required_count"] == result["valid_count"] == 1
    rows = read_csv(root / "output" / mode / "data_output.csv")
    assert len(rows) == 1 and rows[0]["SIRA"] == "42" and rows[0]["VERI1"] == "Tek gösterge"


@pytest.mark.parametrize("value,code", [(b"", "MISSING_REQUIRED_DATA"), (b"<son>NaN</son>", "INVALID_VALUE")])
def test_failed_live_after_removal_preserves_old_set_until_next_success(workspace, http_mock, value, code):
    root, config, parser = workspace
    _, replies = http_mock
    assert main.run("live", config)["status"] == "success"
    snapshot = root / "output/live/data_output.csv"
    audit = snapshot.parent / "operational.csv"
    before, history = snapshot.read_bytes(), audit.read_bytes()
    parser.remove_section("INDICATOR:EUR")
    write_config(config, parser)
    replies[PARITY_URL] = [xml_quotes().replace(b"<son>10,1250</son>", value)]
    failed = main.run("live", config)
    assert failed["status"] == "fail" and failed["output_code"] == code
    assert failed["required_count"] == 8 and failed["data_output_updated"] == "false"
    assert snapshot.read_bytes() == before
    assert "EUR" in {row["VERI1"] for row in read_csv(snapshot)}
    assert audit.read_bytes().startswith(history)

    replies[PARITY_URL] = [xml_quotes()]
    assert main.run("live", config)["status"] == "success"
    assert len(read_csv(snapshot)) == 8 and "EUR" not in {row["VERI1"] for row in read_csv(snapshot)}
    records = read_csv(audit)
    assert [row["status"] for row in records] == ["success", "fail", "success"]
    assert [row["data_output_updated"] for row in records] == ["true", "false", "true"]


def test_required_false_does_not_disable_existing_live_indicator(workspace, http_mock):
    root, config, parser = workspace
    parser["INDICATOR:USD"]["required"] = "false"
    write_config(config, parser)
    result = main.run("live", config)
    assert result["status"] == "success" and result["required_count"] == 8 and result["valid_count"] == 9
    assert len(read_csv(root / "output/live/data_output.csv")) == 9
    assert read_csv(root / "output/live/data_output.csv")[0]["VERI1"] == "USD"


@pytest.mark.parametrize("mode", ["test", "live"])
@pytest.mark.parametrize("missing", ["symbol", "value", "change", "mapping"])
def test_optional_missing_data_is_not_required_but_row_is_retained(workspace, http_mock, mode, missing):
    root, config, parser = workspace
    _, replies = http_mock
    parser["INDICATOR:USD"]["required"] = "false"
    parser["VALIDATION"]["test_allow_nan"] = "false"
    xml = xml_quotes()
    if missing == "symbol":
        parser["INDICATOR:USD"]["symbol"] = "ABSENT_OPTIONAL_SYMBOL"
    elif missing == "mapping":
        parser["INDICATOR:USD"].update(url="", test_file="", symbol="", value_field="", change_field="", change_meaning="")
    elif missing == "value":
        xml = xml.replace(b"<son>10,1250</son>", b"")
    else:
        xml = xml.replace(b"<gunlukyuzde>0,25</gunlukyuzde>", b"")
    write_config(config, parser)
    replies[PARITY_URL] = [xml]
    (root / "input/test/parity.rtf").write_bytes(rtf_document(xml))
    result = main.run(mode, config)
    assert result["status"] == "success" and result["required_count"] == result["valid_count"] == 8
    assert result["data_output_updated"] == "true" and json.loads(result["missing_fields"])
    rows = read_csv(root / "output" / mode / "data_output.csv")
    assert len(rows) == 9 and rows[0]["VERI1"] == "USD"
    assert "NaN" in (rows[0]["VERI2"], rows[0]["VERI3"])
    assert len(read_csv(root / "output" / mode / "operational.csv")) == 1


@pytest.mark.parametrize("mode", ["test", "live"])
def test_optional_invalid_number_still_uses_existing_error_handling(workspace, http_mock, mode):
    root, config, parser = workspace
    _, replies = http_mock
    parser["INDICATOR:USD"]["required"] = "false"
    write_config(config, parser)
    assert main.run(mode, config)["status"] == "success"
    snapshot = root / "output" / mode / "data_output.csv"
    before = snapshot.read_bytes()
    xml = xml_quotes().replace(b"<son>10,1250</son>", b"<son>bad</son>")
    replies[PARITY_URL] = [xml]
    (root / "input/test/parity.rtf").write_bytes(rtf_document(xml))
    result = main.run(mode, config)
    assert result["output_code"] == "INVALID_VALUE" and result["status"] == "fail"
    assert snapshot.read_bytes() == before


def test_no_indicator_sections_is_a_config_error_and_preserves_snapshot(workspace, http_mock):
    root, config, parser = workspace
    calls, _ = http_mock
    assert main.run("live", config)["status"] == "success"
    snapshot = root / "output/live/data_output.csv"
    before = snapshot.read_bytes()
    for name in parser.sections():
        if name.startswith("INDICATOR:"):
            parser.remove_section(name)
    write_config(config, parser)
    calls.clear()
    result = main.run("live", config)
    assert result["output_code"] == "CONFIG_ERROR" and not calls
    assert snapshot.read_bytes() == before
    assert len(read_csv(snapshot.parent / "operational.csv")) == 2


def test_missing_required_flag_is_still_a_configuration_error(workspace, http_mock):
    root, config, parser = workspace
    calls, _ = http_mock
    del parser["INDICATOR:USD"]["required"]
    write_config(config, parser)
    result = main.run("live", config)
    assert result["output_code"] == "CONFIG_ERROR" and not calls
    assert not (root / "output/live/data_output.csv").exists()
