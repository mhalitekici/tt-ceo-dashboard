"""Read LIVE settings and dynamically configured indicators."""

from configparser import ConfigParser, SectionProxy
from configparser import Error as IniError
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .errors import ConfigError


@dataclass(frozen=True)
class OutputPaths:
    directory: Path
    operational_filename: str = "operation_log.csv"
    data_filename: str = "borsa_data_output.csv"


@dataclass(frozen=True)
class IndicatorConfig:
    key: str
    required: bool
    url: str
    symbol: str
    value_field: str
    change_field: str
    transform: str
    tip: str
    yerlesim: str
    sira: int
    veri1: str
    decimal_places: int
    change_decimal_places: int
    root_tag: str
    record_path: str
    symbol_field: str
    max_jump_percent: Decimal | None
    max_value: Decimal | None
    min_value: Decimal | None = None
    max_daily_change_percent: Decimal | None = None


@dataclass(frozen=True)
class Settings:
    root: Path
    outputs: OutputPaths
    indicators: tuple[IndicatorConfig, ...]
    timezone: ZoneInfo
    timeout_seconds: float
    max_retries: int
    retry_delay_seconds: float
    max_source_bytes: int


def read_ini(path: Path) -> ConfigParser:
    parser = ConfigParser(interpolation=None)
    try:
        with path.open(encoding="utf-8-sig") as handle:
            parser.read_file(handle)
    except (OSError, UnicodeError, IniError) as exc:
        raise ConfigError(f"Yapılandırma okunamadı: {path}: {exc}") from exc
    return parser


def load_output_paths(parser: ConfigParser, root: Path) -> OutputPaths:
    try:
        section = parser["OUTPUT"]
        directory = root / "output"
        if section["directory"].strip() != "output":
            raise ValueError("Çıktı dizini output olmalıdır")
        if directory.is_symlink() or directory.resolve() != root.resolve() / "output":
            raise ValueError("Output dizini proje dışına yönlendirilemez")
        outputs = OutputPaths(directory)
        for key in ("operational_filename", "data_filename"):
            name = getattr(outputs, key)
            if section[key].strip() != name:
                raise ValueError(f"{key} = {name} olmalıdır")
            target = directory / name
            if target.is_symlink() or target.resolve().parent != directory.resolve():
                raise ValueError(f"CSV yolu doğrudan output dizininde olmalıdır: {target}")
        return outputs
    except (KeyError, ValueError, OSError, RuntimeError, IniError) as exc:
        raise ConfigError(f"OUTPUT yapılandırması geçersiz: {exc}") from exc


def _number(section: SectionProxy, key: str, minimum: float, maximum: float) -> float:
    value = Decimal(section[key].strip())
    if not value.is_finite() or not Decimal(str(minimum)) <= value <= Decimal(str(maximum)):
        raise ValueError(f"{key}: {minimum}..{maximum} aralığında olmalıdır")
    return float(value)


def _integer(section: SectionProxy, key: str, minimum: int, maximum: int) -> int:
    value = int(section[key])
    if not minimum <= value <= maximum:
        raise ValueError(f"{key}: {minimum}..{maximum} aralığında olmalıdır")
    return value


def _text(section: SectionProxy, key: str) -> str:
    value = section[key].strip()
    if not value or any(char in value for char in "\r\n\x00"):
        raise ValueError(f"{section.name}.{key}: boş veya geçersiz metin")
    return value


def _optional_limit(section: SectionProxy, key: str, *, allow_zero: bool = False) -> Decimal | None:
    text = section.get(key, "").strip()
    if not text:
        return None
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"{section.name}.{key}: geçersiz eşik ({text!r}); ondalık ayırıcı olarak nokta kullanılan sayı gerekir") from exc
    if not value.is_finite() or value < 0 or (value == 0 and not allow_zero):
        raise ValueError(f"{section.name}.{key}: sonlu ve {'negatif olmayan' if allow_zero else 'pozitif'} sayı gerekir")
    if len(value.as_tuple().digits) > 100 or abs(value.adjusted()) > 100:
        raise ValueError(f"{section.name}.{key}: desteklenen sayı büyüklüğü aşıldı")
    return value


def load_settings(parser: ConfigParser, root: Path, outputs: OutputPaths) -> Settings:
    try:
        general, xml = parser["GENERAL"], parser["XML"]
        if general["timezone"].strip() != "Europe/Istanbul":
            raise ValueError("CSV saat dilimi Europe/Istanbul olmalıdır")
        timezone = ZoneInfo("Europe/Istanbul")
        indicators = []
        for name in parser.sections():
            if not name.startswith("INDICATOR:"):
                continue
            key = name.removeprefix("INDICATOR:").strip()
            if not key:
                raise ValueError("Gösterge bölümünün kimliği boş olamaz")
            section = parser[name]
            allowed_options = {
                "required", "url", "symbol", "value_field", "change_field", "change_meaning",
                "transform", "tip", "yerlesim", "sira", "veri1", "decimal_places",
                "change_decimal_places", "root_tag", "record_path", "symbol_field",
                "min_value", "max_value", "max_daily_change_percent", "max_jump_percent",
            }
            unknown_options = set(section) - allowed_options
            if unknown_options:
                raise ValueError(f"{name}: bilinmeyen gösterge parametresi: {', '.join(sorted(unknown_options))}")
            min_value = _optional_limit(section, "min_value")
            max_value = _optional_limit(section, "max_value")
            if min_value is not None and max_value is not None and min_value > max_value:
                raise ValueError(f"{name}: min_value ({min_value}) max_value ({max_value}) değerinden büyük olamaz")
            url = _text(section, "url")
            parsed = urlsplit(url)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
                raise ValueError(f"{key}: geçersiz HTTP(S) URL")
            _ = parsed.port
            if _text(section, "change_meaning") != "daily_percent":
                raise ValueError(f"{key}: change_meaning=daily_percent olmalıdır")
            transform = _text(section, "transform")
            if transform not in {"direct", "reciprocal"}:
                raise ValueError(f"{key}: transform direct veya reciprocal olmalıdır")
            tip, yerlesim = _text(section, "tip"), _text(section, "yerlesim")
            if tip not in {"doviz", "borsa"} or yerlesim != "altbar":
                raise ValueError(f"{key}: tip doviz/borsa ve yerlesim altbar olmalıdır")
            indicators.append(IndicatorConfig(
                key=key, required=section.getboolean("required"), url=url,
                symbol=_text(section, "symbol"), value_field=_text(section, "value_field"),
                change_field=_text(section, "change_field"), transform=transform,
                tip=tip, yerlesim=yerlesim, sira=_integer(section, "sira", 1, 9999),
                veri1=_text(section, "veri1"), decimal_places=_integer(section, "decimal_places", 0, 18),
                change_decimal_places=_integer(section, "change_decimal_places", 0, 18),
                root_tag=section.get("root_tag", xml["root_tag"]).strip(),
                record_path=section.get("record_path", xml["record_path"]).strip(),
                symbol_field=section.get("symbol_field", xml["symbol_field"]).strip(),
                max_jump_percent=_optional_limit(section, "max_jump_percent", allow_zero=True),
                max_value=max_value, min_value=min_value,
                max_daily_change_percent=_optional_limit(section, "max_daily_change_percent", allow_zero=True),
            ))
            if indicators[-1].required is None:
                raise ValueError(f"{key}: required alanı tanımlanmalıdır")
            if not all((indicators[-1].root_tag, indicators[-1].record_path, indicators[-1].symbol_field)):
                raise ValueError(f"{key}: XML kökü, kayıt yolu ve sembol alanı boş olamaz")
        if not indicators:
            raise ValueError("En az bir INDICATOR bölümü tanımlanmalıdır")
        for attribute in ("key", "sira", "veri1"):
            if len({getattr(item, attribute) for item in indicators}) != len(indicators):
                raise ValueError(f"Gösterge {attribute} değerleri benzersiz olmalıdır")
        source_roots = {}
        for indicator in indicators:
            if source_roots.setdefault(indicator.url, indicator.root_tag) != indicator.root_tag:
                raise ValueError(f"Aynı kaynağa farklı XML kökleri atanamaz: {indicator.url}")
        return Settings(
            root=root, outputs=outputs, indicators=tuple(sorted(indicators, key=lambda item: item.sira)),
            timezone=timezone, timeout_seconds=_number(general, "timeout_seconds", 0.1, 600),
            max_retries=_integer(general, "max_retries", 0, 10),
            retry_delay_seconds=_number(general, "retry_delay_seconds", 0, 300),
            max_source_bytes=_integer(general, "max_source_bytes", 1024, 50_000_000),
        )
    except (KeyError, ValueError, InvalidOperation, IniError, ZoneInfoNotFoundError, OSError) as exc:
        raise ConfigError(f"Yapılandırma geçersiz: {exc}") from exc
