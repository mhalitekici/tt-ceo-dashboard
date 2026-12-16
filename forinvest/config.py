"""Validate non-secret settings against the dashboard contract."""

import os
import re
from configparser import ConfigParser, SectionProxy
from configparser import Error as IniError
from dataclasses import dataclass
from datetime import time
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .errors import ConfigError


@dataclass(frozen=True)
class OutputPaths:
    directory: Path
    environment: str

    def __post_init__(self):
        if self.environment not in {"TEST", "PROD"} or self.directory != private_path(self.directory.parent, "output"):
            raise ConfigError("Geçersiz ortam veya çıktı dizini")

    @property
    def source(self):
        return self.directory / "borsa_data_output.csv"

    @property
    def audit(self):
        return self.directory / "operation_log.csv"

    def child(self, *parts):
        return private_path(self.directory.parent, "output", *parts)

    @property
    def web_root(self):
        return self.child("web")

    @property
    def runtime(self):
        return self.child(".runtime")

    @property
    def run_lock(self):
        return self.runtime / ".run.lock"

    @property
    def receipt(self):
        return self.runtime / "commit.json"

    @property
    def destination(self):
        return self.child("web", "data") / "market.csv"


@dataclass(frozen=True)
class IndicatorConfig:
    key: str
    required: bool
    symbol: str
    transform: str
    tip: str
    yerlesim: str
    sira: int
    veri1: str
    decimal_places: int
    change_decimal_places: int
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
    snapshot_url: str
    platform: str
    app_name: str
    app_version: str
    minimum_request_interval_seconds: int
    refresh_time: time
    fields: tuple[str, ...]
    interval_minutes: int

    @property
    def environment(self):
        return self.outputs.environment


# Prevent accidental swaps of financial semantics during configuration edits.
CONTRACT = {
    "USD": ("USDTRY", "USD"), "EUR": ("EURTRY", "EUR"), "USD_EUR": ("EURUSD", "USD/EUR"),
    "GR_ALTIN": ("GAUTRY", "GR ALTIN"), "BIST_100": ("XU100", "BIST 100"),
    "TTKOM": ("TTKOM", "TTKOM"), "TCELL": ("TCELL", "TCELL"),
}

FIELD_NAMES = {
    "symbol": "Code", "description": "Description", "price": "Last",
    "daily_percent": "DailyChangePercent", "source_timestamp": "DateTime", "previous_close": "PreviousClose",
}
TEST_URL = "https://test-snapshot-rl.foreks.com/feed/snapshot"
SYMBOL_URL = "https://feed-definition.foreks.com/symbol/search"
FIELD_URL = "https://feed-definition.foreks.com/field/search"


def private_path(root: Path, *parts: str) -> Path:
    path = root.resolve()
    for part in parts:
        path = path / part
        if path.is_symlink() or path.resolve() != path or path.is_junction():
            raise ConfigError("Özel dizin yönlendirilemez")
    return path


def check_endpoint(environment: str, url: str) -> None:
    if environment == "TEST" and url == TEST_URL:
        return
    # Independent operator allowlist. No implicit production host.
    host = os.environ.get("FORINVEST_PROD_HOST", "")
    if (environment == "PROD" and re.fullmatch(r"[a-z0-9][a-z0-9-]*[.]foreks[.]com", host)
            and not host.startswith(("test", "feed-definition"))
            and url == f"https://{host}/feed/snapshot"):
        return
    raise ConfigError("Snapshot adresi ve yetkili ortam uyuşmuyor")


def read_ini(path: Path) -> ConfigParser:
    parser = ConfigParser(interpolation=None)
    try:
        with path.open(encoding="utf-8-sig") as handle:
            parser.read_file(handle)
    except (OSError, UnicodeError, IniError):
        raise ConfigError("Yapılandırma okunamadı") from None
    return parser


def load_output_paths(parser: ConfigParser, root: Path) -> OutputPaths:
    try:
        section = parser["OUTPUT"]
        outputs = OutputPaths(private_path(root, "output"), parser["FORINVEST"]["environment"])
        expected = dict(directory="output", operational_filename=outputs.audit.name,
                        data_filename=outputs.source.name, runtime_directory=".runtime",
                        web_directory="web")
        if dict(section) != expected:
            raise ConfigError("OUTPUT yolları sabit dosya sözleşmesiyle uyuşmuyor")
        for target in (outputs.source, outputs.audit):
            if target.is_symlink() or target.resolve().parent != outputs.directory:
                raise ConfigError("Güvensiz CSV yolu")
        return outputs
    except (KeyError, ValueError, OSError, RuntimeError, IniError):
        raise ConfigError("OUTPUT yapılandırması geçersiz") from None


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
        general, vendor = parser["GENERAL"], parser["FORINVEST"]
        if (parser.defaults() or set(vendor) != {
                "environment", "snapshot_url", "symbol_definition_url", "field_definition_url",
                "company", "resource", "platform", "app_name", "app_version",
                "minimum_request_interval_seconds", "production_approved"}
                or set(general) != {"timezone", "timeout_seconds", "max_retries", "retry_delay_seconds", "max_source_bytes"}
                or dict(parser["FIELDS"]) != FIELD_NAMES
                or set(parser["DEFINITIONS"]) != {"refresh_time"}
                or set(parser["SCHEDULER"]) != {"interval_minutes"}):
            raise ConfigError("Eksik veya tanımsız ayar")
        refresh = parser["DEFINITIONS"]["refresh_time"]
        if not re.fullmatch(r"[0-9]{2}:[0-9]{2}", refresh):
            raise ConfigError("refresh_time SS:DD biçiminde olmalı")
        env = vendor["environment"]
        check_endpoint(env, vendor["snapshot_url"])
        if (vendor.getboolean("production_approved") != (env == "PROD")
                or outputs.environment != env
                or vendor["symbol_definition_url"] != SYMBOL_URL or vendor["field_definition_url"] != FIELD_URL
                or vendor["company"] != "FOREKS" or vendor["resource"] != "default"
                or vendor["platform"] not in {"web", "mobile", "sdk"}
                or not re.fullmatch(r"[A-Za-z0-9]{1,40}_[A-Za-z0-9][A-Za-z0-9_]{0,60}", vendor["app_name"])
                or not re.fullmatch(r"[0-9]{1,6}(?:[.][0-9]{1,8}){1,3}", vendor["app_version"])):
            raise ConfigError("Forinvest başlıkları, ortam veya onay geçersiz")
        if general["timezone"].strip() != "Europe/Istanbul":
            raise ValueError("CSV saat dilimi Europe/Istanbul olmalıdır")
        timezone = ZoneInfo("Europe/Istanbul")
        indicators = []
        for name in parser.sections():
            if name in {"GENERAL", "OUTPUT", "FORINVEST", "FIELDS", "DEFINITIONS", "TICKER", "SCHEDULER"}:
                continue
            if not name.startswith("INDICATOR:"):
                raise ConfigError("Bilinmeyen bölüm")
            key = name.removeprefix("INDICATOR:").strip()
            if not key:
                raise ValueError("Gösterge bölümünün kimliği boş olamaz")
            section = parser[name]
            allowed_options = {
                "required", "symbol",
                "transform", "tip", "yerlesim", "sira", "veri1", "decimal_places",
                "change_decimal_places",
                "min_value", "max_value", "max_daily_change_percent", "max_jump_percent",
            }
            unknown_options = set(section) - allowed_options
            if unknown_options:
                raise ValueError(f"{name}: bilinmeyen gösterge parametresi: {', '.join(sorted(unknown_options))}")
            min_value = _optional_limit(section, "min_value")
            max_value = _optional_limit(section, "max_value")
            if min_value is not None and max_value is not None and min_value > max_value:
                raise ValueError(f"{name}: min_value ({min_value}) max_value ({max_value}) değerinden büyük olamaz")
            transform = _text(section, "transform")
            if transform not in {"direct", "reciprocal"}:
                raise ValueError(f"{key}: transform direct veya reciprocal olmalıdır")
            tip, yerlesim = _text(section, "tip"), _text(section, "yerlesim")
            if tip not in {"doviz", "borsa"} or yerlesim != "altbar":
                raise ValueError(f"{key}: tip doviz/borsa ve yerlesim altbar olmalıdır")
            indicators.append(IndicatorConfig(
                key=key, required=section.getboolean("required"),
                symbol=_text(section, "symbol"), transform=transform,
                tip=tip, yerlesim=yerlesim, sira=_integer(section, "sira", 1, 9999),
                veri1=_text(section, "veri1"), decimal_places=_integer(section, "decimal_places", 0, 18),
                change_decimal_places=_integer(section, "change_decimal_places", 0, 18),
                max_jump_percent=_optional_limit(section, "max_jump_percent", allow_zero=True),
                max_value=max_value, min_value=min_value,
                max_daily_change_percent=_optional_limit(section, "max_daily_change_percent", allow_zero=True),
            ))
            if indicators[-1].required is None:
                raise ValueError(f"{key}: required alanı tanımlanmalıdır")
        if {i.key for i in indicators} != set(CONTRACT):
            raise ValueError("Yedi gösterge tanımı gereklidir")
        if len(indicators) != len(CONTRACT):
            raise ConfigError("Yinelenen gösterge")
        for item in indicators:
            if (CONTRACT.get(item.key) != (item.symbol, item.veri1)
                    or item.transform != ("reciprocal" if item.symbol == "EURUSD" else "direct")
                    or item.sira != list(CONTRACT).index(item.key) + 1
                    or item.tip != ("doviz" if item.sira <= 4 else "borsa")):
                raise ConfigError("Geçersiz sembol")
        return Settings(
            fields=tuple(parser["FIELDS"][key] for key in FIELD_NAMES),
            refresh_time=time.fromisoformat(refresh),
            interval_minutes=_integer(parser["SCHEDULER"], "interval_minutes", 5, 1440),
            snapshot_url=vendor["snapshot_url"], platform=vendor["platform"],
            app_name=vendor["app_name"], app_version=vendor["app_version"],
            minimum_request_interval_seconds=_integer(vendor, "minimum_request_interval_seconds", 10, 120),
            root=root, outputs=outputs, indicators=tuple(sorted(indicators, key=lambda item: item.sira)),
            timezone=timezone, timeout_seconds=_number(general, "timeout_seconds", 0.1, 60),
            max_retries=_integer(general, "max_retries", 0, 3),
            retry_delay_seconds=_number(general, "retry_delay_seconds", 11, 120),
            max_source_bytes=_integer(general, "max_source_bytes", 1024, 50_000_000),
        )
    except (KeyError, ValueError, InvalidOperation, IniError, ZoneInfoNotFoundError, OSError) as exc:
        raise ConfigError("Yapılandırma geçersiz") from exc
