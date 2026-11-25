from xml.etree import ElementTree as ET

import pytest

from ticker.prepare_site import prepare


def test_iis_allowlist_headers_csp_and_only_static_files(tmp_path):
    target = tmp_path / "public"
    prepare(target, ["https://mstr.test.invalid", "https://portal.test.invalid:8443"])
    assert {p.name for p in target.iterdir()} == {"index.html", "ticker.css", "market-data.js", "ticker.js", "web.config", "data"}
    root = ET.parse(target / "web.config").getroot()
    headers = {v.get("name"): v.get("value") for v in root.findall("./system.webServer/httpProtocol/customHeaders/add")}
    assert "frame-ancestors https://mstr.test.invalid https://portal.test.invalid:8443" in headers["Content-Security-Policy"]
    assert "no-store" in headers["Cache-Control"]
    extensions = root.find("./system.webServer/security/requestFiltering/fileExtensions")
    assert extensions.get("allowUnlisted") == "false"
    hidden = {v.get("segment") for v in root.findall("./system.webServer/security/requestFiltering/hiddenSegments/add")}
    assert {"operation_log.csv", "borsa_data_output.csv", "conf.txt", "config.txt", "output", "state", "logs"} <= hidden
    allowed = {v.get("fileExtension") for v in extensions.findall("add")}
    assert allowed == {".html", ".css", ".js", ".csv", "."}
    assert root.find("./system.webServer/security/access").get("sslFlags") == "Ssl"
    assert root.find("./system.webServer/staticContent/mimeMap").get("mimeType") == "text/csv; charset=utf-8"


@pytest.mark.parametrize("origin", ["http://mstr.invalid", "https://mstr.invalid/path", "https://*.invalid", "https://mstr.invalid;evil", "https://u:p@mstr.invalid", "https://mstr.invalid/"])
def test_csp_rejects_unapproved_patterns(tmp_path, origin):
    with pytest.raises(ValueError):
        prepare(tmp_path / "public", [origin])
