from decimal import Decimal

import pytest
from conftest import rtf_document, xml_quotes

from config import load_output_paths, load_settings
from errors import DashboardError
from processor import direction, process_data, reciprocal
from xml_parser import extract_xml_from_rtf, parse_decimal, parse_xml


def test_rtf_extracts_xml_and_resolves_encoding_declaration():
    raw = rtf_document(xml_quotes())
    text = extract_xml_from_rtf(raw)
    assert "\\rtf" not in text
    assert "encoding=" not in text
    record = parse_xml(text).record("USDTRY", "./data", "sembol")
    assert record.findtext("son") == "10,1250"


def test_rtf_unicode_and_hex_escapes():
    raw = br"{\rtf1\ansi\ansicpg1254 <dataveri><data><sembol>T\'dcFE \u305?</sembol></data></dataveri>}"
    record = parse_xml(extract_xml_from_rtf(raw)).record("TÜFE ı", "./data", "sembol")
    assert record is not None


@pytest.mark.parametrize("raw", [
    b"<dataveri/>", br"{\rtf1 <dataveri/>", br"{\rtf1 <dataveri/>}}",
    br"{\rtf1 <dataveri/>}garbage", br"{\rtf1 \'xx}", br"{\rtf1 \u?}",
    br"{\rtf1 \bin3 xyz}", br"{\rtf1 no XML}",
])
def test_corrupt_rtf_is_error(raw):
    with pytest.raises(DashboardError, match="RTF") as error:
        extract_xml_from_rtf(raw)
    assert error.value.code == "RTF_PARSE_ERROR"


def test_safe_xml_rejects_dtd_and_malformed_xml():
    for xml in (b"<dataveri>", b"<html/>", b'<!DOCTYPE dataveri [<!ENTITY x "1">]><dataveri>&x;</dataveri>'):
        with pytest.raises(DashboardError) as error:
            parse_xml(xml)
        assert error.value.code == "XML_PARSE_ERROR"


@pytest.mark.parametrize("symbol,expected", [
    ("USDTRY", "10.1250"), ("EURTRY", "20.2500"), ("GLDGR", "300.50"),
    ("TTKOM", "50.25"), ("TCELL", "100.50"),
])
def test_verified_symbols_read_by_exact_match(symbol, expected):
    document = parse_xml(xml_quotes())
    record = document.record(symbol, "./data", "sembol")
    assert parse_decimal(record.findtext("son")) == Decimal(expected)
    assert document.record(symbol[:-1], "./data", "sembol") is None


def test_duplicate_symbols_are_rejected():
    document = parse_xml(xml_quotes([("USDTRY", "1", "0"), ("USDTRY", "2", "0")]))
    with pytest.raises(DashboardError, match="yinelenen"):
        document.record("USDTRY", "./data", "sembol")


@pytest.mark.parametrize("text,expected", [
    ("49,9691", "49.9691"), ("0,0686", "0.0686"), ("-0,74", "-0.74"),
    ("11000", "11000"), ("11000.00", "11000"), ("11.000,00", "11000"),
    (" 0 ", "0"), ("+10,00", "10"), ("-0.00", "0"),
])
def test_decimal_conversion(text, expected):
    assert parse_decimal(text) == Decimal(expected)


@pytest.mark.parametrize("text", ["", "NaN", "sNaN", "Infinity", "-Infinity", "None", "null", "1e4", "1,2,3", "1.23,45", "1 000,25", "%0,36"])
def test_invalid_numbers_are_rejected(text):
    with pytest.raises(DashboardError) as error:
        parse_decimal(text)
    assert error.value.code == "INVALID_VALUE"


@pytest.mark.parametrize("value,expected", [("0.25", "up"), ("-0.25", "down"), ("0", "stabil"), ("-0", "stabil"), (None, "NaN")])
def test_direction(value, expected):
    assert direction(Decimal(value) if value is not None else None) == expected


def test_reciprocal_price_and_exact_percentage():
    value, change = reciprocal(Decimal("2"), Decimal("25"))
    assert value == Decimal("0.5")
    assert change == Decimal("-20")  # Negating 25 would be mathematically wrong.
    assert reciprocal(Decimal("2"), Decimal("-20"))[1] == Decimal("25")
    assert reciprocal(Decimal("2"), Decimal("0"))[1] == 0


@pytest.mark.parametrize("value,change", [("0", "0"), ("-1", "0"), ("1", "-100"), ("1", "-101")])
def test_invalid_reciprocal(value, change):
    with pytest.raises(DashboardError):
        reciprocal(Decimal(value), Decimal(change))


def test_partial_missing_fields_are_nan_only_in_test(workspace):
    root, _, parser = workspace
    settings = load_settings(parser, root, "test", load_output_paths(parser, root))
    # Keep a real zero percentage while omitting the price field.
    document = parse_xml(b"<dataveri><data><sembol>USDTRY</sembol><gunlukyuzde>0</gunlukyuzde></data></dataveri>")
    documents = {root / "input/test/parity.rtf": document}
    result = process_data(settings, "test", documents)
    assert not result.errors
    assert result.rows[0]["VERI2"] == "NaN"
    assert result.rows[0]["VERI3"] == "0.0000"
    assert result.rows[0]["VERI4"] == "stabil"
    assert result.rows[1]["VERI3"] == result.rows[1]["VERI4"] == "NaN"
    live = process_data(settings, "live", {})
    assert len(live.errors) == 9


def test_rounded_zero_direction_matches_csv(workspace):
    root, _, parser = workspace
    settings = load_settings(parser, root, "test", load_output_paths(parser, root))
    document = parse_xml(xml_quotes([("USDTRY", "1", "-0,000000001")]))
    result = process_data(settings, "test", {root / "input/test/parity.rtf": document})
    assert result.rows[0]["VERI3"] == "0.0000"
    assert result.rows[0]["VERI4"] == "stabil"
