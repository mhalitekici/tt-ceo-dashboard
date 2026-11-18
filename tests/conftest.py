"""Explicitly synthetic, temporary inputs. No vendor fixture is fabricated."""

import csv
import io
from configparser import ConfigParser
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[1]
PARITY_URL = "https://fixtures.invalid/parity.xml"
BIST_URL = "https://fixtures.invalid/bist.xml"
SYNTHETIC_QUOTES = [
    ("USDTRY", "10,1250", "0,25"),
    ("EURTRY", "20,2500", "-0,50"),
    ("EURUSD", "2,0000", "25,00"),
    ("GLDGR", "300,50", "0,00"),
    ("TEST_BIST100", "11000", "0,00"),
    ("TTKOM", "50,25", "-0,74"),
    ("TCELL", "100,50", "0,68"),
    ("TEST_CPI_ANNUAL", "33,25", "0,10"),
    ("TEST_CPI_MONTHLY", "2,25", "-0,20"),
]


def pytest_addoption(parser):
    parser.addoption(
        "--vendor-fixtures", action="store_true", default=False,
        help="Yerel vendor RTF dosyalarini yalnizca acik talep ile test et.",
    )


@pytest.fixture(autouse=True)
def block_real_http(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Otomatik testlerde gercek HTTP yasaktir; http_mock kullanin")
    monkeypatch.setattr("matriks_client.urlopen", forbidden)


def xml_quotes(quotes=SYNTHETIC_QUOTES) -> bytes:
    entries = "".join(
        f"<data><sembol>{symbol}</sembol><son>{value}</son>"
        f"<gunlukyuzde>{change}</gunlukyuzde><tarih>02.11.2026 15:58:33</tarih>"
        "<simge>**yukari**</simge></data>"
        for symbol, value, change in quotes
    )
    return f'<?xml version="1.0" encoding="utf-8"?><dataveri>{entries}</dataveri>'.encode()


def rtf_document(xml: bytes) -> bytes:
    # A minimal synthetic RTF wrapper for converter tests only.
    text = xml.decode().replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
    return ("{\\rtf1\\ansi\\ansicpg1254 " + text + "}").encode("cp1254")


def write_config(path: Path, parser: ConfigParser) -> None:
    with path.open("w", encoding="utf-8") as handle:
        parser.write(handle)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture
def workspace(tmp_path):
    parser = ConfigParser(interpolation=None)
    parser.read(PROJECT / "conf.txt", encoding="utf-8")
    # Keep the original nine synthetic regression cases independent of the
    # production switch from monthly/annual CPI to a single value-only index.
    parser.remove_section("INDICATOR:TUFE_ENDEKSI")
    for key, label, order in (("TUFE_YILLIK", "TÜFE Yıllık", "8"), ("TUFE_AYLIK", "TÜFE Aylık", "9")):
        parser[f"INDICATOR:{key}"] = dict(parser["INDICATOR:GR_ALTIN"])
        parser[f"INDICATOR:{key}"].update(tip="ekonomi", veri1=label, sira=order)
    parser["GENERAL"]["retry_delay_seconds"] = "0"
    keys = [name.removeprefix("INDICATOR:") for name in parser.sections() if name.startswith("INDICATOR:")]
    for key, (symbol, _, _) in zip(keys, SYNTHETIC_QUOTES, strict=True):
        section = parser[f"INDICATOR:{key}"]
        is_bist = key in {"BIST_100", "TTKOM", "TCELL"}
        section["url"] = BIST_URL if is_bist else PARITY_URL
        section["test_file"] = "input/test/bist.rtf" if is_bist else "input/test/parity.rtf"
        section["symbol"] = symbol
        section["value_field"] = "son"
        section["change_field"] = "gunlukyuzde"
        section["change_meaning"] = "daily_percent"  # Only synthetic test semantics.
    directory = tmp_path / "input/test"
    directory.mkdir(parents=True)
    for name, quotes in (("parity.rtf", SYNTHETIC_QUOTES[:4] + SYNTHETIC_QUOTES[7:]), ("bist.rtf", SYNTHETIC_QUOTES[4:7])):
        (directory / name).write_bytes(rtf_document(xml_quotes(quotes)))
    path = tmp_path / "conf.txt"
    write_config(path, parser)
    return tmp_path, path, parser


class FakeResponse(io.BytesIO):
    status = 200

    def __init__(self, content: bytes, url: str):
        super().__init__(content)
        self.url = url
        self.headers = {}

    def geturl(self):
        return self.url


@pytest.fixture
def http_mock(monkeypatch):
    calls = []
    replies = {}

    def open_mock(request, timeout):
        url = request.full_url
        calls.append((url, timeout))
        defaults = {
            PARITY_URL: xml_quotes(SYNTHETIC_QUOTES[:4] + SYNTHETIC_QUOTES[7:]),
            BIST_URL: xml_quotes(SYNTHETIC_QUOTES[4:7]),
        }
        if url not in replies and url not in defaults:
            pytest.fail(f"Beklenmeyen HTTP URL: {url}")
        sequence = replies.get(url, [defaults.get(url)])
        reply = sequence.pop(0) if len(sequence) > 1 else sequence[0]
        if isinstance(reply, Exception):
            raise reply
        return FakeResponse(reply, url)

    monkeypatch.setattr("matriks_client.urlopen", open_mock)
    return calls, replies
