"""Normalize configured financial indicators and reject invalid values."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, DecimalException, localcontext

from .config import IndicatorConfig, Settings
from .errors import DashboardError


DATA_COLUMNS = ["INSERT_TIMESTAMP", "TIP", "YERLESIM", "SIRA", "VERI1", "VERI2", "VERI3", "VERI4"]


@dataclass
class ProcessedData:
    rows: list[dict[str, str]]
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


def validate_value(indicator: IndicatorConfig, value: Decimal, previous: Decimal | None) -> None:
    if not value.is_finite() or value <= 0:
        raise DashboardError("INVALID_VALUE", f"Geçersiz Last değeri ({value}). Değer sıfırdan büyük ve sonlu olmalıdır")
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


def process_data(settings: Settings, quotes: dict, previous_values=None) -> ProcessedData:
    result = ProcessedData([], [], {})
    for indicator in settings.indicators:
        previous = (previous_values or {}).get(indicator.veri1)
        try:
            quote = quotes.get(indicator.symbol)
            if quote is None:
                raise DashboardError("MISSING_REQUIRED_DATA", "Snapshot kaydı yok")
            value, change = quote.last, quote.change
            if indicator.transform == "reciprocal":
                value, change = reciprocal(value, change)
            validate_value(indicator, value, previous)
            validate_change(indicator, change)
            serialized_value = format_decimal(value, indicator.decimal_places)
            serialized_change = format_decimal(change, indicator.change_decimal_places)
            if Decimal(serialized_value) <= 0:
                raise DashboardError("INVALID_VALUE", "Değer, ayarlı ondalık hassasiyetinde sıfıra yuvarlanıyor")
            result.rows.append(dict(zip(DATA_COLUMNS, [
                "", indicator.tip, indicator.yerlesim, str(indicator.sira), indicator.veri1,
                serialized_value, serialized_change, direction(Decimal(serialized_change)),
            ])))
            result.indicator_results[indicator.key] = "OK"
        except DashboardError as exc:
            message = f"{indicator.symbol} {exc.code}"
            result.indicator_results[indicator.key] = exc.code
            # Preserve optionality for absent symbols/fields, without publishing NaN.
            # Source failures and malformed numeric values still fail the run.
            optional_missing = not indicator.required and exc.code == "MISSING_REQUIRED_DATA"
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
