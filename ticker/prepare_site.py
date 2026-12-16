"""Stage the small static allowlist and explicit iframe CSP. No IIS/OS changes."""

import html
from pathlib import Path
from urllib.parse import urlsplit

from forinvest.config import private_path
from ticker.publisher import atomic_write, read_bounded


def prepare(web_root: Path, ancestors: list[str], *, production=False, disclaimer="", attribution="") -> None:
    if production and not disclaimer.strip():
        raise ValueError("PROD onaylı metin gerektirir")
    source = Path(__file__).resolve().parent / "web"
    if web_root.name != "web" or web_root.parent.name != "output":
        raise ValueError("Yayın kökü output/web olmalı")
    web_root = private_path(web_root.parent.parent, "output", "web")
    data_dir = private_path(web_root, "data")
    for origin in ancestors:
        parsed = urlsplit(origin)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or
                parsed.path or parsed.query or parsed.fragment or parsed.netloc != parsed.netloc.strip() or
                any(c in origin for c in " ;'*\"\r\n\t<>")):
            raise ValueError("Her iframe origin'i yalnızca https://alanadi[:port] biçiminde olmalıdır")
        _ = parsed.port
    if production and not ancestors:
        raise ValueError("En az bir onaylı MicroStrategy origin'i gerekir")
    template = (source / "web.config").read_text(encoding="utf-8")
    if ancestors:
        origins = html.escape(" ".join(dict.fromkeys(ancestors)))
        template = template.replace("frame-ancestors 'none'", "frame-ancestors " + origins)
    data_dir.mkdir(parents=True, exist_ok=True)
    page = (source / "index.html").read_text(encoding="utf8")
    if production:
        page = page.replace('data-environment="TEST"', 'data-environment="PROD"').replace("TEST · ", "")
    for key, text in (("disclaimer", disclaimer), ("attribution", attribution)):
        page = page.replace(f'<p id="{key}"></p>', f'<p id="{key}">{html.escape(text)}</p>')
    assets = {name: (source / name).read_bytes() for name in ("ticker.css", "market-data.js", "ticker.js")}
    assets["web.config"] = template.encode("utf-8")
    assets["index.html"] = page.encode("utf-8")
    for name, content in assets.items():
        dest = web_root / name
        if not dest.exists() or read_bounded(dest) != content:
            atomic_write(dest, content, lambda data: data.decode("utf-8"))


def prepare_configured(paths, parser):
    section = parser["TICKER"]
    if set(section) != {"frame_ancestors", "disclaimer", "attribution"}:
        raise ValueError("Geçersiz TICKER ayarı")
    prepare(paths.web_root, section["frame_ancestors"].split(), production=paths.environment == "PROD",
            disclaimer=section["disclaimer"], attribution=section["attribution"])
