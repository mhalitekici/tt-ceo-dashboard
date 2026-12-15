"""Strict XML parsing, exact symbol lookup and decimal conversion."""

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from xml.etree.ElementTree import Element, ParseError

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

from .errors import ConfigError, DashboardError

@dataclass
class XMLDocument:
    root: Element
    _indexes: dict[tuple[str, str], dict[str, Element]] = field(default_factory=dict)

    def record(self, symbol: str, record_path: str, symbol_field: str) -> Element | None:
        key = (record_path, symbol_field)
        if key not in self._indexes:
            index = {}
            try:
                elements = self.root.findall(record_path)
                if not elements:
                    raise DashboardError("XML_PARSE_ERROR", f"Beklenen XML enstrüman kayıtları bulunamadı: {record_path}")
                for element in elements:
                    value = field_text(element, symbol_field)
                    if value:
                        if value in index:
                            raise DashboardError("INVALID_VALUE", f"XML içinde yinelenen sembol: {value}")
                        index[value] = element
                if not index:
                    raise DashboardError("XML_PARSE_ERROR", f"Enstrüman kayıtlarının {symbol_field} alanları okunamadı")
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
    if len(matches[0]):
        raise DashboardError("INVALID_VALUE", f"XML alanı yalın metin olmalıdır: {path}")
    return matches[0].text.strip() or None


def parse_xml(content: bytes | str, expected_root: str = "dataveri") -> XMLDocument:
    try:
        if not content or not content.strip():
            raise ValueError("Boş XML yanıtı")
        root = ElementTree.fromstring(content, forbid_dtd=True, forbid_entities=True, forbid_external=True)
        if root.tag != expected_root:
            raise ValueError(f"Beklenen XML kökü {expected_root}, gelen {root.tag}")
        return XMLDocument(root)
    except (ParseError, DefusedXmlException, ValueError, LookupError, UnicodeError) as exc:
        preview = content.decode("utf-8", errors="replace") if isinstance(content, bytes) else content
        if "matriks" in preview.casefold() and "filtre" in preview.casefold():
            raise DashboardError("XML_PARSE_ERROR", "Matriks IP filtreleme yanıtı; sunucu çıkış IP yetkisi kontrol edilmelidir") from exc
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
