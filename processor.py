"""Normalize configured indicators and validate their values."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, DecimalException, localcontext
from pathlib import Path

from config import Settings
from errors import DashboardError
from xml_parser import XMLDocument, field_text, parse_decimal

NAN = "NaN"
DATA_COLUMNS = ["INSERT_TIMESTAMP", "TIP", "YERLESIM", "SIRA", "VERI1", "VERI2", "VERI3", "VERI4"]


@dataclass
class ProcessedData:
    rows: list[dict[str, str]]
    valid_count: int
    missing_fields: list[str]
    errors: list[DashboardError]
    source_dates: dict[str, str]


def direction(value: Decimal | None) -> str:
    if value is None:
        return NAN
    if not value.is_finite():
        raise DashboardError("INVALID_VALUE", "Yön için sonlu bir değişim değeri gerekir")
    return "up" if value > 0 else "down" if value < 0 else "stabil"


def reciprocal(value: Decimal, change: Decimal | None) -> tuple[Decimal, Decimal | None]:
    if value <= 0 or (change is not None and change <= -100):
        raise DashboardError("INVALID_VALUE", "Ters kur için fiyat pozitif ve günlük değişim > -100 olmalıdır")
    with localcontext() as context:
        context.prec = 120
        # p_inverse = 100 * (1 / (1 + p / 100) - 1)
        # Algebraic form avoids subtractive loss around p == 0.
        return 1 / value, -100 * change / (100 + change) if change is not None else None


def format_decimal(value: Decimal | None, places: int) -> str:
    if value is None:
        return NAN
    if not value.is_finite():
        raise DashboardError("INVALID_VALUE", "Sonlu olmayan sayısal çıktı")
    with localcontext() as context:
        context.prec = 140
        quantized = value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    if quantized == 0:
        quantized = abs(quantized)
    return format(quantized, "f")


def process_data(settings: Settings, mode: str, documents: dict[str | Path, XMLDocument]) -> ProcessedData:
    result = ProcessedData([], 0, [], [], {})
    allow_missing = mode == "test" and settings.test_allow_nan
    for indicator in settings.indicators:
        row = dict(zip(DATA_COLUMNS, ["", indicator.tip, indicator.yerlesim, str(indicator.sira), indicator.veri1, NAN, NAN, NAN]))
        source = indicator.test_file if mode == "test" else indicator.url
        document = documents.get(source)
        missing = []
        value = change = None
        try:
            record = document.record(indicator.symbol, indicator.record_path, indicator.symbol_field) if document and indicator.symbol else None
            if record is None:
                missing.append(f"{indicator.key}.symbol[{indicator.symbol or 'yapılandırılmadı'}]")
            else:
                for field_name, path in (("VERI2", indicator.value_field), ("VERI3", indicator.change_field)):
                    if field_name == "VERI3" and indicator.value_only:
                        continue  # No percentage or direction is inferred for a value-only index.
                    text = field_text(record, path)
                    if text is None:
                        missing.append(f"{indicator.key}.{field_name}[{path or 'yapılandırılmadı'}]")
                    elif field_name == "VERI2":
                        value = parse_decimal(text)
                    else:
                        change = parse_decimal(text)
                source_date = field_text(record, indicator.source_date_field)
                if source_date:
                    result.source_dates[indicator.key] = source_date
            if indicator.transform == "reciprocal":
                if value is not None:
                    value, change = reciprocal(value, change)
                elif change is not None:
                    _, change = reciprocal(Decimal(1), change)
            row["VERI2"] = format_decimal(value, indicator.decimal_places)
            row["VERI3"] = format_decimal(change, indicator.change_decimal_places)
            # Derive direction from the serialized percentage, including rounded zero.
            row["VERI4"] = direction(Decimal(row["VERI3"]) if change is not None else None)
            if not missing:
                result.valid_count += 1
            elif indicator.required and not allow_missing:
                result.errors.append(DashboardError("MISSING_REQUIRED_DATA", f"{indicator.key}: zorunlu veri eksik"))
        except DashboardError as exc:
            result.errors.append(exc)
            missing.append(f"{indicator.key}: {exc}")
        except DecimalException as exc:
            result.errors.append(DashboardError("INVALID_VALUE", f"{indicator.key}: ondalık hesaplama başarısız: {exc}"))
            missing.append(f"{indicator.key}.numeric")
        result.missing_fields.extend(missing)
        result.rows.append(row)
    return result
