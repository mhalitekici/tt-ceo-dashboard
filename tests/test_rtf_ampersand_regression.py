"""Regressions for literal ampersands in the supplied BIST RTF descriptions."""

import logging

import pytest
from conftest import read_csv, rtf_document, xml_quotes

import main
from errors import DashboardError
from xml_parser import extract_xml_from_rtf, parse_xml


def test_bist_description_ampersands_preserve_every_record_and_text(caplog):
    descriptions = (
        ("SILVR", "SILVERLINE ENDUSTRI & TICARET AS"),
        ("TMPOL", "TEMAPOL POLIMER PLASTIK & INS AS"),
    )
    records = "".join(
        f"<data><sembol>{symbol}</sembol><aciklama>{description}</aciklama></data>"
        for symbol, description in descriptions
    )
    original = xml_quotes().decode().replace("</dataveri>", records + "</dataveri>")
    with caplog.at_level(logging.WARNING):
        extracted = extract_xml_from_rtf(rtf_document(original.encode()))
    assert "2 çıplak &" in caplog.text
    document = parse_xml(extracted)
    assert len(document.root.findall("./data")) == 11
    for symbol, description in descriptions:
        assert document.record(symbol, "./data", "sembol").findtext("aciklama") == description
    for symbol, value in (("TTKOM", "50,25"), ("TCELL", "100,50")):
        assert document.record(symbol, "./data", "sembol").findtext("son") == value


def test_valid_entities_comments_cdata_and_processing_instructions_are_untouched(caplog):
    original = (
        '<dataveri><!-- <aciklama>A & B</aciklama> -->'
        '<?fixture <aciklama>C & D</aciklama> ?>'
        '<data><sembol>TEST</sembol>'
        '<aciklama>&amp; &lt; &gt; &quot; &apos; &#38; &#x26;</aciklama>'
        '<extra><![CDATA[<aciklama>E & F</aciklama>]]></extra>'
        '</data></dataveri>'
    )
    extracted = extract_xml_from_rtf(rtf_document(original.encode()))
    assert extracted == original
    assert "uyumluluk" not in caplog.text
    record = parse_xml(extracted).record("TEST", "./data", "sembol")
    assert record.findtext("aciklama") == '& < > " \' & &'
    assert record.findtext("extra") == "<aciklama>E & F</aciklama>"


@pytest.mark.parametrize("xml", [
    "<dataveri><aciklama>&unknown;</aciklama></dataveri>",
    "<dataveri><aciklama>&amp</aciklama></dataveri>",
    "<dataveri><aciklama>&#0;</aciklama></dataveri>",
    "<dataveri><aciklama>A\x01 & B</aciklama></dataveri>",
    '<dataveri><data name="A & B"/></dataveri>',
    "<dataveri><son>1 & 2</son></dataveri>",
    "<dataveri><aciklama>A & B</different></dataveri>",
    '<!DOCTYPE dataveri [<!ENTITY x "secret">]><dataveri><aciklama>A & B</aciklama>&x;</dataveri>',
])
def test_other_malformed_xml_and_unsafe_entities_still_fail(xml):
    extracted = extract_xml_from_rtf(rtf_document(xml.encode()))
    with pytest.raises(DashboardError) as error:
        parse_xml(extracted)
    assert error.value.code == "XML_PARSE_ERROR"


def test_live_xml_parser_does_not_repair_raw_description_ampersands():
    with pytest.raises(DashboardError) as error:
        parse_xml(b"<dataveri><aciklama>A & B</aciklama></dataveri>")
    assert error.value.code == "XML_PARSE_ERROR"


def test_fixture_compatibility_is_audited_and_all_quotes_are_published(workspace):
    root, config, _ = workspace
    xml = xml_quotes().replace(
        b"<sembol>TTKOM</sembol>",
        b"<sembol>TTKOM</sembol><aciklama>A & B</aciklama>",
    )
    (root / "input/test/bist.rtf").write_bytes(rtf_document(xml))
    result = main.run("test", config)
    assert result["status"] == "success" and result["valid_count"] == 9
    rows = read_csv(root / "output/test/data_output.csv")
    assert len(rows) == 9 and rows[5]["VERI2"] == "50.25" and rows[6]["VERI2"] == "100.50"
    assert len(read_csv(root / "output/test/operational.csv")) == 1
    assert "1 çıplak &" in (root / "logs/test/application.log").read_text(encoding="utf-8")
