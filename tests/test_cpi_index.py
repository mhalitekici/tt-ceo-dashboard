"""Synthetic value-only index tests; no real CPI symbol or field is invented."""

from dataclasses import replace

import pytest
from conftest import PARITY_URL, PROJECT, read_csv, rtf_document, write_config, xml_quotes

import main
from config import load_output_paths, load_settings, read_ini
from errors import DashboardError
from processor import DATA_COLUMNS, process_data
from storage import write_snapshot
from xml_parser import parse_xml

INDEX_SECTION = "INDICATOR:TUFE_ENDEKSI"
INDEX_URL = "https://fixtures.invalid/cpi-index.xml"
INDEX_XML = b"<dataveri><data><sembol>TEST_CPI_INDEX</sembol><index_value>1234,56</index_value></data></dataveri>"


@pytest.fixture
def index_workspace(workspace, http_mock):
    root, config, parser = workspace
    for name in ("INDICATOR:TUFE_YILLIK", "INDICATOR:TUFE_AYLIK"):
        parser.remove_section(name)
    parser[INDEX_SECTION] = dict(read_ini(PROJECT / "conf.txt")[INDEX_SECTION])
    # These are deliberately synthetic names, restricted to pytest's tmp_path.
    parser[INDEX_SECTION].update(
        required="true", url=INDEX_URL, symbol="TEST_CPI_INDEX", value_field="index_value",
        test_file="input/test/cpi-index.rtf",
    )
    write_config(config, parser)
    (root / "input/test/cpi-index.rtf").write_bytes(rtf_document(INDEX_XML))
    http_mock[1][INDEX_URL] = [INDEX_XML]
    return root, config, parser


def test_actual_config_has_one_cpi_index_and_no_unsupported_monthly_or_annual_cpi():
    parser = read_ini(PROJECT / "conf.txt")
    assert not parser.has_section("INDICATOR:TUFE_YILLIK")
    assert not parser.has_section("INDICATOR:TUFE_AYLIK")
    for mode in ("test", "live"):
        settings = load_settings(parser, PROJECT, mode, load_output_paths(parser, PROJECT))
        index = next(item for item in settings.indicators if item.key == "TUFE_ENDEKSI")
        assert index.veri1 == "TÜFE ENDEKSİ" and index.tip == "ekonomi" and index.yerlesim == "altbar"
        assert index.url == "https://web.matriksdata.com/FinanceDataCenter/DataXML/OnlineDBMatriks.aspx?PiyasaKod=28"
        assert index.symbol == parser[INDEX_SECTION]["symbol"]
        assert index.value_field == parser[INDEX_SECTION]["value_field"]
        assert index.value_only and not index.change_field and index.transform == "direct"
        assert len(settings.indicators) == 8
        assert len({item.sira for item in settings.indicators}) == 8


@pytest.mark.parametrize("mode", ["test", "live"])
@pytest.mark.parametrize("required", ["true", "false"])
def test_index_value_publishes_without_percentage_or_direction(index_workspace, http_mock, mode, required):
    root, config, parser = index_workspace
    parser[INDEX_SECTION]["required"] = required
    parser["VALIDATION"]["test_allow_nan"] = "false"
    write_config(config, parser)
    result = main.run(mode, config)
    assert result["status"] == "success" and result["valid_count"] == 8
    assert result["required_count"] == (8 if required == "true" else 7)
    assert result["missing_fields"] == "[]"
    rows = read_csv(root / "output" / mode / "data_output.csv")
    assert len(rows) == 8 and list(rows[-1]) == DATA_COLUMNS
    index = rows[-1]
    assert index["VERI1"] == "TÜFE ENDEKSİ" and index["VERI2"] == "1234.56"
    assert index["VERI3"] == index["VERI4"] == "NaN"
    assert index["TIP"] == "ekonomi" and index["YERLESIM"] == "altbar" and index["SIRA"] == "8"
    assert len(read_csv(root / "output" / mode / "operational.csv")) == 1


@pytest.mark.parametrize("mode", ["test", "live"])
def test_index_remove_restore_preserves_other_indicators_and_environment(index_workspace, http_mock, mode):
    root, config, parser = index_workspace
    for seed_mode in ("test", "live"):
        assert main.run(seed_mode, config)["status"] == "success"
    other_mode = "live" if mode == "test" else "test"
    other = {name: (root / "output" / other_mode / name).read_bytes() for name in ("data_output.csv", "operational.csv")}
    directory = root / "output" / mode
    original = read_csv(directory / "data_output.csv")
    original_financial = [{key: value for key, value in row.items() if key != "INSERT_TIMESTAMP"} for row in original[:-1]]
    history = (directory / "operational.csv").read_bytes()
    index = dict(parser[INDEX_SECTION])
    parser.remove_section(INDEX_SECTION)
    write_config(config, parser)
    calls, _ = http_mock
    calls.clear()
    assert main.run(mode, config)["status"] == "success"
    rows = read_csv(directory / "data_output.csv")
    assert len(rows) == 7 and "TÜFE ENDEKSİ" not in {row["VERI1"] for row in rows}
    assert [{key: value for key, value in row.items() if key != "INSERT_TIMESTAMP"} for row in rows] == original_financial
    assert INDEX_URL not in {url for url, _ in calls}
    if mode == "live":
        assert len(calls) == 2  # Existing shared-URL optimization is unchanged.
    parser[INDEX_SECTION] = index
    write_config(config, parser)
    assert main.run(mode, config)["status"] == "success"
    restored = read_csv(directory / "data_output.csv")
    assert len(restored) == 8 and restored[-1]["VERI1"] == "TÜFE ENDEKSİ"
    assert restored[-1]["VERI3"] == restored[-1]["VERI4"] == "NaN"
    assert (directory / "operational.csv").read_bytes().startswith(history)
    assert [row["status"] for row in read_csv(directory / "operational.csv")] == ["success"] * 3
    for name, before in other.items():
        assert (root / "output" / other_mode / name).read_bytes() == before


@pytest.mark.parametrize("bad,code", [
    (b"<dataveri/>", "MISSING_REQUIRED_DATA"),
    (INDEX_XML.replace(b"<index_value>1234,56</index_value>", b""), "MISSING_REQUIRED_DATA"),
    (INDEX_XML.replace(b"1234,56", b"NaN"), "INVALID_VALUE"),
    (INDEX_XML.replace(b"1234,56", b"bad"), "INVALID_VALUE"),
    (b"IP filtering message", "XML_PARSE_ERROR"),
])
def test_failed_live_index_preserves_last_success(index_workspace, http_mock, bad, code):
    root, config, _ = index_workspace
    assert main.run("live", config)["status"] == "success"
    snapshot = root / "output/live/data_output.csv"
    audit = snapshot.parent / "operational.csv"
    before, history = snapshot.read_bytes(), audit.read_bytes()
    http_mock[1][INDEX_URL] = [bad]
    result = main.run("live", config)
    assert result["status"] == "fail" and result["output_code"] == code
    assert result["data_output_updated"] == "false" and snapshot.read_bytes() == before
    assert audit.read_bytes().startswith(history) and len(read_csv(audit)) == 2


def test_other_required_indicator_still_requires_its_change(index_workspace, http_mock):
    root, config, _ = index_workspace
    assert main.run("live", config)["status"] == "success"
    snapshot = root / "output/live/data_output.csv"
    before = snapshot.read_bytes()
    http_mock[1][PARITY_URL] = [xml_quotes().replace(b"<gunlukyuzde>0,25</gunlukyuzde>", b"")]
    result = main.run("live", config)
    assert result["output_code"] == "MISSING_REQUIRED_DATA"
    assert snapshot.read_bytes() == before and "USD.VERI3" in result["missing_fields"]


@pytest.mark.parametrize("extra", [b"<gunlukyuzde>99</gunlukyuzde>", b"<gunlukyuzde>bad</gunlukyuzde><simge>up</simge>"])
def test_value_only_index_never_uses_market_change_or_icon(index_workspace, http_mock, extra):
    root, config, _ = index_workspace
    http_mock[1][INDEX_URL] = [INDEX_XML.replace(b"</data>", extra + b"</data>")]
    assert main.run("live", config)["status"] == "success"
    row = read_csv(root / "output/live/data_output.csv")[-1]
    assert row["VERI2"] == "1234.56" and row["VERI3"] == row["VERI4"] == "NaN"


@pytest.mark.parametrize("key,value", [("change_field", "gunlukyuzde"), ("transform", "reciprocal")])
def test_inconsistent_value_only_configuration_is_rejected(index_workspace, http_mock, key, value):
    root, config, parser = index_workspace
    parser[INDEX_SECTION][key] = value
    write_config(config, parser)
    result = main.run("live", config)
    assert result["output_code"] == "CONFIG_ERROR" and not http_mock[0]
    assert not (root / "output/live/data_output.csv").exists()


@pytest.mark.parametrize("column,value", [("VERI3", "0.0000"), ("VERI4", "stabil"), ("VERI2", "NaN")])
def test_snapshot_validation_cannot_publish_fabricated_change_or_missing_index(index_workspace, column, value):
    root, _, parser = index_workspace
    settings = load_settings(parser, root, "live", load_output_paths(parser, root))
    index = next(item for item in settings.indicators if item.key == "TUFE_ENDEKSI")
    settings = replace(settings, indicators=(index,))
    result = process_data(settings, "live", {INDEX_URL: parse_xml(INDEX_XML)})
    assert not result.errors
    snapshot = root / "output/live/data_output.csv"
    write_snapshot(snapshot, result.rows, settings, "live")
    before = snapshot.read_bytes()
    rows = [dict(row) for row in result.rows]
    rows[0][column] = value
    with pytest.raises(DashboardError, match="NaN|CSV"):
        write_snapshot(snapshot, rows, settings, "live")
    assert snapshot.read_bytes() == before
