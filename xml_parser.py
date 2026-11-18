"""RTF decoding with a narrow fixture compatibility rule and strict safe XML."""

import codecs
import logging
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from xml.etree.ElementTree import Element, ParseError

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from striprtf.striprtf import rtf_to_text

from errors import ConfigError, DashboardError

_RTF_CONTROL_WORD = re.compile(rb"\\([a-zA-Z]+)(-?\d+)? ?")
_FIXTURE_DESCRIPTION = re.compile(
    r"<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\?.*?\?>|"
    r"<aciklama>(?P<description>[^<]*)</aciklama>",
    re.DOTALL,
)


def _escape_fixture_description_ampersands(text: str, logger: logging.Logger) -> str:
    """Preserve literal '& ' in vendor RTF descriptions as XML character data.

    Only an ampersand followed by whitespace in a plain aciklama element is
    unambiguously literal. Existing entities, CDATA, comments, other fields and
    ambiguous/broken references are left untouched for the strict XML parser.
    """
    repaired_count = 0

    def replace(match: re.Match[str]) -> str:
        nonlocal repaired_count
        description = match.group("description")
        if description is None:
            return match.group(0)
        escaped, count = re.subn(r"&(?=\s)", "&amp;", description)
        repaired_count += count
        return f"<aciklama>{escaped}</aciklama>"

    escaped_text = _FIXTURE_DESCRIPTION.sub(replace, text)
    if repaired_count:
        logger.warning(
            "RTF XML uyumluluk düzeltmesi: aciklama metnindeki %s çıplak & "
            "karakteri &amp; olarak kodlandı; açıklama metni ve kayıtlar korundu",
            repaired_count,
        )
    return escaped_text


def extract_xml_from_rtf(content: bytes, *, logger: logging.Logger | None = None) -> str:
    """Require an RTF document, validate grouping/escapes, then decode its text."""
    try:
        raw = content.removeprefix(codecs.BOM_UTF8)
        if not re.match(rb"\{\\rtf1\b", raw):
            raise ValueError("Dosya gerçek bir RTF1 belgesi değil")
        # striprtf is a text converter, so structural validation is done here.
        depth, position = 0, 0
        while position < len(raw):
            token = raw[position:position + 1]
            if token == b"\\":
                if position + 1 >= len(raw):
                    raise ValueError("RTF sonunda eksik escape")
                following = raw[position + 1:position + 2]
                if following == b"'":
                    if not re.fullmatch(rb"[0-9a-fA-F]{2}", raw[position + 2:position + 4]):
                        raise ValueError("RTF hex escape geçersiz")
                    position += 4
                elif following.isalpha():
                    match = _RTF_CONTROL_WORD.match(raw, position)
                    assert match is not None
                    if match[1] == b"bin":
                        raise ValueError("İkili RTF içeriği XML fixture olarak desteklenmez")
                    if match[1] == b"u" and match[2] is None:
                        raise ValueError("RTF Unicode escape değeri eksik")
                    position = match.end()
                else:
                    position += 2  # Escaped braces must not alter group depth.
                continue
            if token == b"{":
                depth += 1
            elif token == b"}":
                depth -= 1
                if depth < 0:
                    raise ValueError("RTF grup kapanışı geçersiz")
                if depth == 0 and raw[position + 1:].strip():
                    raise ValueError("RTF belgesinden sonra beklenmeyen içerik")
            position += 1
        if depth:
            raise ValueError("RTF grupları kapanmamış")
        codepage = re.search(rb"\\ansicpg(\d+)", raw)
        encoding = "cp" + codepage[1].decode("ascii") if codepage else "cp1252"
        rtf = raw.decode(encoding, errors="strict")
        text = rtf_to_text(rtf, encoding=encoding, errors="strict").strip().lstrip("\ufeff")
        if not text.startswith("<"):
            raise ValueError("RTF metni XML ile başlamıyor")
        # The RTF decoder has already resolved character encoding. Ignore only
        # the XML declaration's byte encoding, not any document content.
        text = re.sub(r'(<\?xml\b[^?]*?)\s+encoding\s*=\s*[\'"][^\'"]*[\'"]', r"\1", text, count=1)
        return _escape_fixture_description_ampersands(text, logger or logging.getLogger(__name__))
    except (ValueError, UnicodeError, LookupError, IndexError) as exc:
        raise DashboardError("RTF_PARSE_ERROR", f"RTF çözümlenemedi: {exc}") from exc


@dataclass
class XMLDocument:
    root: Element
    _indexes: dict[tuple[str, str], dict[str, Element]] = field(default_factory=dict)

    def record(self, symbol: str, record_path: str, symbol_field: str) -> Element | None:
        key = (record_path, symbol_field)
        if key not in self._indexes:
            index = {}
            try:
                for element in self.root.findall(record_path):
                    value = field_text(element, symbol_field)
                    if value:
                        if value in index:
                            raise DashboardError("INVALID_VALUE", f"XML içinde yinelenen sembol: {value}")
                        index[value] = element
            except (SyntaxError, KeyError) as exc:
                raise ConfigError(f"XML eşleştirme yolu geçersiz: {exc}") from exc
            self._indexes[key] = index
        return self._indexes[key].get(symbol)


def field_text(element: Element, path: str) -> str | None:
    if not path:
        return None
    try:
        matches = element.findall(path)
    except (SyntaxError, KeyError) as exc:
        raise ConfigError(f"XML alan yolu geçersiz: {path}: {exc}") from exc
    if len(matches) > 1:
        raise DashboardError("INVALID_VALUE", f"XML alanı birden fazla kez mevcut: {path}")
    if not matches or matches[0].text is None:
        return None
    return matches[0].text.strip() or None


def parse_xml(content: bytes | str, expected_root: str = "dataveri") -> XMLDocument:
    try:
        root = ElementTree.fromstring(content, forbid_dtd=True, forbid_entities=True, forbid_external=True)
        if root.tag != expected_root:
            raise ValueError(f"Beklenen XML kökü {expected_root}, gelen {root.tag}")
        return XMLDocument(root)
    except (ParseError, DefusedXmlException, ValueError, LookupError) as exc:
        raise DashboardError("XML_PARSE_ERROR", f"XML çözümlenemedi: {exc}") from exc


def parse_decimal(text: str) -> Decimal:
    """Accept plain decimal or Turkish grouping; reject ambiguous/malformed numbers."""
    value = text.strip()
    if "," in value:
        # A dot is grouping only when a decimal comma is also present.
        if not re.fullmatch(r"[+-]?(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+),[0-9]+", value):
            raise DashboardError("INVALID_VALUE", f"Geçersiz Türkçe sayı: {text!r}")
        value = value.replace(".", "").replace(",", ".")
    elif not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", value):
        raise DashboardError("INVALID_VALUE", f"Geçersiz sayı: {text!r}")
    try:
        number = Decimal(value)
        if not number.is_finite() or len(number.as_tuple().digits) > 100:
            raise InvalidOperation
        return number
    except InvalidOperation as exc:
        raise DashboardError("INVALID_VALUE", f"Geçersiz/çok büyük sayı: {text!r}") from exc
