"""Normalize configured financial indicators and reject invalid values."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, DecimalException, localcontext

from .config import IndicatorConfig, Settings
from .errors import DashboardError
from .xml_parser import XMLDocument, field_text, parse_decimal

DATA_COLUMNS = ["INSERT_TIMESTAMP", "TIP", "YERLESIM", "SIRA", "VERI1", "VERI2", "VERI3", "VERI4"]


@dataclass
class ProcessedData:
    rows: list[dict[str, str]]
    valid_count: int
    errors: list[DashboardError]
    indicator_results: dict[str, str]


def direction(value: Decimal) -> str:
    if not value.is_finite():
        raise DashboardError("INVALID_VALUE", "Yön için sonlu bir değişim değeri gerekir")
    return "up" if value > 0 else "down" if value < 0 else "stable"


def reciprocal(value: Decimal, change: Decimal) -> tuple[Decimal, Decimal]:
    if not value.is_finite() or not change.is_finite() or value <= 0 or change <= -100:
        raise DashboardError("INVALID_VALUE", "Ters kur için fiyat pozitif ve günlük değişim > -100 olmalıdır")
    with localcontext() as context:
        context.prec = 240
        # p_inverse = 100 * (1 / (1 + p / 100) - 1), without subtractive loss.
        return 1 / value, -100 * change / (100 + change)


def format_decimal(value: Decimal, places: int) -> str:
    if not value.is_finite():
        raise DashboardError("INVALID_VALUE", "Sonlu olmayan sayısal çıktı")
    with localcontext() as context:
        context.prec = 240
        quantized = value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    if quantized == 0:
        quantized = abs(quantized)
    return format(quantized, "f")


def read_number(document_record, path: str) -> Decimal:
    text = field_text(document_record, path)
    if text is None:
        raise DashboardError("MISSING_REQUIRED_DATA", f"{path} alanı yok veya boş")
    try:
        return parse_decimal(text)
    except DashboardError as exc:
        raise DashboardError(exc.code, f"Geçersiz {path} değeri ({text!r}). Sonlu sayısal değer gerekir") from exc


def validate_value(indicator: IndicatorConfig, value: Decimal, previous: Decimal | None) -> None:
    if not value.is_finite() or value <= 0:
        raise DashboardError("INVALID_VALUE", f"Geçersiz {indicator.value_field} değeri ({value}). Değer sıfırdan büyük ve sonlu olmalıdır")
    if indicator.min_value is not None and value < indicator.min_value:
        raise DashboardError("VALUE_LIMIT_EXCEEDED", f"Değer {value}, izin verilen minimum değer {indicator.min_value} (min_value) altında")
    if indicator.max_value is not None and value > indicator.max_value:
        raise DashboardError("VALUE_LIMIT_EXCEEDED", f"Değer {value}, izin verilen maksimum değer {indicator.max_value} (max_value) üzerinde")
    if indicator.max_jump_percent is not None and previous is not None:
        with localcontext() as context:
            context.prec = 240
            jump = abs(value - previous) / previous * 100
        if jump > indicator.max_jump_percent:
            raise DashboardError("JUMP_LIMIT_EXCEEDED", f"Önceki değer {previous}, yeni değer {value}; mutlak sapma %{jump:.4f}, max_jump_percent sınırı %{indicator.max_jump_percent}")


def validate_change(indicator: IndicatorConfig, change: Decimal) -> None:
    if not change.is_finite():
        raise DashboardError("INVALID_VALUE", f"Geçersiz günlük değişim ({change}). Sonlu sayı gerekir")
    if indicator.max_daily_change_percent is not None and change.copy_abs() > indicator.max_daily_change_percent:
        raise DashboardError("DAILY_CHANGE_LIMIT_EXCEEDED", f"Günlük değişim %{change}, izin verilen maksimum mutlak değişim %{indicator.max_daily_change_percent} (max_daily_change_percent)")


def process_data(
    settings: Settings, documents: dict[str, XMLDocument],
    previous_values: dict[str, Decimal] | None = None,
    source_errors: dict[str, DashboardError] | None = None,
) -> ProcessedData:
    result = ProcessedData([], 0, [], {})
    previous_values, source_errors = previous_values or {}, source_errors or {}
    for indicator in settings.indicators:
        problems = []
        previous = previous_values.get(indicator.veri1)
        try:
            if indicator.url in source_errors:
                raise source_errors[indicator.url]
            document = documents.get(indicator.url)
            record = document.record(indicator.symbol, indicator.record_path, indicator.symbol_field) if document else None
            if record is None:
                raise DashboardError("MISSING_REQUIRED_DATA", f"XML içinde {indicator.symbol_field}={indicator.symbol} sembolü bulunamadı")
            numbers = []
            for path in (indicator.value_field, indicator.change_field):
                try:
                    numbers.append(read_number(record, path))
                except DashboardError as exc:
                    problems.append(exc)
            if problems:
                first = next((error for error in problems if error.code != "MISSING_REQUIRED_DATA"), problems[0])
                raise DashboardError(first.code, "; ".join(str(error) for error in problems))
            value, change = numbers
            if value <= 0:
                raise DashboardError("INVALID_VALUE", f"Geçersiz {indicator.value_field} değeri ({value}). Değer sıfırdan büyük olmalıdır")
            if indicator.transform == "reciprocal":
                value, change = reciprocal(value, change)
            validate_value(indicator, value, previous)
            validate_change(indicator, change)
            serialized_value = format_decimal(value, indicator.decimal_places)
            serialized_change = format_decimal(change, indicator.change_decimal_places)
            if parse_decimal(serialized_value) <= 0:
                raise DashboardError("INVALID_VALUE", "Değer, ayarlı ondalık hassasiyetinde sıfıra yuvarlanıyor")
            result.rows.append(dict(zip(DATA_COLUMNS, [
                "", indicator.tip, indicator.yerlesim, str(indicator.sira), indicator.veri1,
                serialized_value, serialized_change, direction(Decimal(serialized_change)),
            ])))
            result.valid_count += 1
            summary = f"başarılı ({serialized_value}; günlük %{serialized_change})"
            result.indicator_results[indicator.key] = summary
        except DashboardError as exc:
            message = f"{indicator.veri1} ({indicator.symbol}): {exc}"
            result.indicator_results[indicator.key] = f"hata, {exc}"
            # Preserve optionality for absent symbols/fields, without publishing NaN.
            # Source failures and malformed numeric values still fail the run.
            optional_missing = not indicator.required and indicator.url not in source_errors and exc.code == "MISSING_REQUIRED_DATA"
            if not optional_missing:
                result.errors.append(DashboardError(exc.code, message))
            else:
                result.indicator_results[indicator.key] += " (isteğe bağlı gösterge çıktıya alınmadı)"
        except DecimalException as exc:
            message = f"{indicator.veri1} ({indicator.symbol}): ondalık hesaplama başarısız: {exc}"
            result.errors.append(DashboardError("INVALID_VALUE", message))
            result.indicator_results[indicator.key] = f"hata, {message}"
        if indicator.max_jump_percent is not None and previous is None:
            result.indicator_results[indicator.key] += ", önceki değer yok: sıçrama kontrolü uygulanmadı"
    if not result.rows and not result.errors:
        result.errors.append(DashboardError("MISSING_REQUIRED_DATA", "Hiçbir geçerli gösterge yok; boş veri seti yayımlanmadı"))
    return result
