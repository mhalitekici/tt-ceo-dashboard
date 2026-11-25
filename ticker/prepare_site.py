"""Stage the small static allowlist and explicit iframe CSP. No IIS/OS changes."""

import argparse
import shutil
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET


def prepare(web_root: Path, ancestors: list[str]) -> None:
    source = Path(__file__).resolve().parent / "web"
    web_root = web_root.resolve()
    project = Path(__file__).resolve().parents[1]
    if project.is_relative_to(web_root) or web_root.is_relative_to(project / "output"):
        raise ValueError("Yayın kökü proje kökünü içeremez veya ana output altında olamaz")
    for origin in ancestors:
        parsed = urlsplit(origin)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or
                parsed.path or parsed.query or parsed.fragment or parsed.netloc != parsed.netloc.strip() or
                any(c in origin for c in " ;'*\"\r\n\t<>")):
            raise ValueError("Her iframe origin'i yalnızca https://alanadi[:port] biçiminde olmalıdır")
        _ = parsed.port
    if not ancestors:
        raise ValueError("En az bir onaylı MicroStrategy origin'i gerekir")
    tree = ET.parse(source / "web.config")
    header = tree.find("./system.webServer/httpProtocol/customHeaders/add[@name='Content-Security-Policy']")
    header.set("value", header.get("value").replace("frame-ancestors 'none'", "frame-ancestors " + " ".join(dict.fromkeys(ancestors))))
    web_root.mkdir(parents=True, exist_ok=True)
    for name in ("index.html", "ticker.css", "market-data.js", "ticker.js"):
        if (source / name).resolve() != web_root / name:
            shutil.copyfile(source / name, web_root / name)
    (web_root / "data").mkdir(exist_ok=True)
    tree.write(web_root / "web.config", encoding="utf-8", xml_declaration=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Statik dosyaları ve MSTR CSP yapılandırmasını hazırla; IIS kurmaz")
    parser.add_argument("--web-root", type=Path, required=True)
    parser.add_argument("--frame-ancestor", action="append", required=True)
    args = parser.parse_args()
    prepare(args.web_root, args.frame_ancestor)
    print(f"Statik yayın dosyaları hazır: {args.web_root.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
