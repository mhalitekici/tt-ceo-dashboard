"""Strict Forinvest JSON decoding and field validation."""

import json
from dataclasses import dataclass
from decimal import Decimal, DecimalException

from .errors import DashboardError


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def _number(text):
    number = Decimal(text)
    if (not number.is_finite() or len(number.as_tuple().digits) > 100
            or abs(number.adjusted()) > 100 or abs(number.as_tuple().exponent) > 200):
        raise ValueError
    return number


def decode(data: bytes):
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=_unique,
                          parse_float=_number, parse_int=_number, parse_constant=_number)
    except (ValueError, DecimalException, RecursionError):
        raise DashboardError("JSON_PARSE_ERROR", "Geçersiz JSON veya yinelenen anahtar") from None


@dataclass(frozen=True)
class Quote:
    last: Decimal
    change: Decimal
    previous_close: Decimal
    timestamp: int
    description: str


def parse_snapshot(data: bytes, indicators, details: dict):
    details["json"] = "failed"
    records = decode(data)
    expected = {item.symbol: item.required for item in indicators}
    details["shape"] = "object" if isinstance(records, dict) else "array" if isinstance(records, list) else "invalid"
    if isinstance(records, dict) and len(expected) == 1:
        records = [records]
    if not isinstance(records, list) or not records:
        raise DashboardError("JSON_PARSE_ERROR", "Snapshot dizisi boş veya geçersiz")
    details.update(json="OK", records=len(records))
    seen, quotes, invalid = set(), {}, {}
    for row in records:
        code = row.get("Code") if isinstance(row, dict) else None
        if not isinstance(code, str) or code not in expected or code in seen:
            raise DashboardError("JSON_PARSE_ERROR", "Bilinmeyen veya yinelenen Code")
        seen.add(code)
        missing = []
        for field in ("Last", "DailyChangePercent", "PreviousClose", "DateTime", "Description"):
            if field not in row:
                missing.append(field)
                continue
            value = row[field]
            if field == "Description":
                valid = isinstance(value, str) and bool(value.strip()) and len(value) <= 512
            elif field == "DateTime":
                valid = (isinstance(value, Decimal) and value.as_tuple().exponent == 0
                         and 10**12 <= value < 10**13)
            else:
                valid = isinstance(value, Decimal) and (field == "DailyChangePercent" or value > 0)
            if not valid:
                invalid[code] = field
        if missing:
            if expected[code]:
                invalid.setdefault(code, ",".join(missing))
            continue
        if code not in invalid:
            quotes[code] = Quote(row["Last"], row["DailyChangePercent"], row["PreviousClose"],
                                 int(row["DateTime"]), row["Description"])
    details["missing"] = sorted(c for c, required in expected.items() if required and c not in seen)
    details["timestamps"] = {c: q.timestamp for c, q in quotes.items()}
    if invalid:
        details["invalid"] = invalid
        raise DashboardError("INVALID_VALUE", "Geçersiz Snapshot alanı: " + ", ".join(
            f"{c}.{field}" for c, field in invalid.items()))
    return quotes
