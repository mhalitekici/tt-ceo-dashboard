"""Read application settings and indicators defined in the configuration."""

from configparser import ConfigParser, SectionProxy
from configparser import Error as IniError
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from errors import ConfigError

@dataclass(frozen=True)
class OutputPaths:
    test_directory: Path
    live_directory: Path
    operational_filename: str
    data_filename: str

    def directory(self, mode: str) -> Path:
        return self.test_directory if mode == "test" else self.live_directory


@dataclass(frozen=True)
class IndicatorConfig:
    key: str
    required: bool
    url: str
    test_file: Path | None
    symbol: str
    value_field: str
    change_field: str
    change_meaning: str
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
    source_date_field: str

    @property
    def value_only(self) -> bool:
        return self.change_meaning == "none"


@dataclass(frozen=True)
class Settings:
    root: Path
    outputs: OutputPaths
    indicators: tuple[IndicatorConfig, ...]
    timezone: ZoneInfo
    interval_minutes: int
    timeout_seconds: float
    max_retries: int
    retry_delay_seconds: float
    max_source_bytes: int
    test_allow_nan: bool


def read_ini(path: Path) -> ConfigParser:
    parser = ConfigParser(interpolation=None)
    try:
        with path.open(encoding="utf-8-sig") as handle:
            parser.read_file(handle)
    except (OSError, UnicodeError, IniError) as exc:
        raise ConfigError(f"Yapılandırma okunamadı: {path}: {exc}") from exc
    return parser


def _path(root: Path, value: str) -> Path:
    return (root / value).resolve()


def _overlap(left: Path, right: Path) -> bool:
    return left == right or left in right.parents or right in left.parents


def load_output_paths(parser: ConfigParser, root: Path) -> OutputPaths:
    try:
        section = parser["OUTPUT"]
        test_value = section["test_directory"].strip()
        live_value = section["live_directory"].strip()
        if not test_value or not live_value:
            raise ValueError("Output dizinleri boş olamaz")
        test, live = _path(root, test_value), _path(root, live_value)
        if _overlap(test, live):
            raise ValueError("TEST ve LIVE dizinleri aynı veya iç içe olamaz")
        # Protect the standard environment directories even after a config edit.
        if _overlap(test, (root / "output/live").resolve()):
            raise ValueError("TEST dizini standart LIVE alanıyla çakışıyor")
        if _overlap(live, (root / "output/test").resolve()):
            raise ValueError("LIVE dizini standart TEST alanıyla çakışıyor")
        for directory in (test, live):
            for reserved in (root / "input", root / "logs", root / "tests", root / ".venv"):
                if _overlap(directory, reserved.resolve()):
                    raise ValueError(f"Output dizini ayrılmış proje alanıyla çakışıyor: {reserved}")
        names = [section["operational_filename"].strip(), section["data_filename"].strip()]
        for name in names:
            if not name or Path(name).name != name or name in {".", ".."} or ":" in name:
                raise ValueError("CSV adları dizin veya sürücü içeremez")
            if not name.lower().endswith(".csv"):
                raise ValueError("Output dosya uzantısı .csv olmalıdır")
        if names[0].casefold() == names[1].casefold():
            raise ValueError("Operational ve Data Output adları farklı olmalıdır")
        # Resolving destinations also catches existing symlink/junction escapes.
        for directory in (test, live):
            for name in names:
                target = directory / name
                if target.is_symlink() or target.resolve().parent != directory:
                    raise ValueError(f"CSV yolu doğrudan output dizininde olmalıdır: {target}")
        return OutputPaths(test, live, *names)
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


def _text(section: SectionProxy, key: str, *, allow_empty: bool = False) -> str:
    value = section[key].strip()
    if (not value and not allow_empty) or any(char in value for char in "\r\n\x00"):
        raise ValueError(f"{section.name}.{key}: boş veya geçersiz metin")
    return value


def load_settings(parser: ConfigParser, root: Path, mode: str, outputs: OutputPaths) -> Settings:
    try:
        general, validation, xml = parser["GENERAL"], parser["VALIDATION"], parser["XML"]
        if general["timezone"].strip() != "Europe/Istanbul":
            raise ValueError("CSV saat dilimi Europe/Istanbul olmalıdır")
        timezone = ZoneInfo("Europe/Istanbul")
        if validation.getboolean("live_allow_nan"):
            raise ValueError("live_allow_nan=true yasaktır")
        if not validation.getboolean("preserve_last_success"):
            raise ValueError("preserve_last_success=false yasaktır")
        test_allow_nan = validation.getboolean("test_allow_nan")
        indicators = []
        for name in parser.sections():
            if not name.startswith("INDICATOR:"):
                continue
            key = name.removeprefix("INDICATOR:")
            if not key.strip():
                raise ValueError("Gösterge bölümünün kimliği boş olamaz")
            section = parser[name]
            required = parser.getboolean(name, "required")
            url = _text(section, "url", allow_empty=True)
            symbol = _text(section, "symbol", allow_empty=True)
            value_field = _text(section, "value_field", allow_empty=True)
            change_field = _text(section, "change_field", allow_empty=True)
            change_meaning = _text(section, "change_meaning", allow_empty=True)
            value_only = change_meaning == "none"
            if value_only and change_field:
                raise ValueError(f"{key}: change_meaning=none için change_field boş olmalıdır")
            required_fields = (url, symbol, value_field) if value_only else (url, symbol, value_field, change_field, change_meaning)
            if mode == "live" and required and not all(required_fields):
                raise ValueError(f"{key}: URL/sembol/değer/değişim alanı veya değişim anlamı yapılandırılmalı")
            if url:
                parsed = urlsplit(url)
                if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
                    raise ValueError(f"{key}: geçersiz HTTP(S) URL")
                _ = parsed.port
            transform = _text(section, "transform")
            if transform not in {"direct", "reciprocal"}:
                raise ValueError(f"{key}: transform direct veya reciprocal olmalıdır")
            if value_only and transform != "direct":
                raise ValueError(f"{key}: change_meaning=none yalnızca transform=direct ile kullanılabilir")
            if transform == "reciprocal" and change_meaning != "daily_percent":
                raise ValueError(f"{key}: reciprocal için change_meaning=daily_percent gerekir")
            fixture = _text(section, "test_file", allow_empty=True)
            test_file = _path(root, fixture) if fixture else None
            if test_file:
                for directory in (outputs.test_directory, outputs.live_directory):
                    if test_file == directory or directory in test_file.parents:
                        raise ValueError(f"{key}: test girdisi output alanında olamaz")
            indicators.append(IndicatorConfig(
                key=key, required=required, url=url, test_file=test_file, symbol=symbol,
                value_field=value_field, change_field=change_field, change_meaning=change_meaning,
                transform=transform, tip=_text(section, "tip"),
                yerlesim=_text(section, "yerlesim"), sira=_integer(section, "sira", 1, 9999),
                veri1=_text(section, "veri1"), decimal_places=_integer(section, "decimal_places", 0, 18),
                change_decimal_places=_integer(section, "change_decimal_places", 0, 18),
                root_tag=section.get("root_tag", xml["root_tag"]).strip(),
                record_path=section.get("record_path", xml["record_path"]).strip(),
                symbol_field=section.get("symbol_field", xml["symbol_field"]).strip(),
                source_date_field=section.get("source_date_field", xml["source_date_field"]).strip(),
            ))
            if not all((indicators[-1].root_tag, indicators[-1].record_path, indicators[-1].symbol_field)):
                raise ValueError(f"{key}: root_tag, record_path ve symbol_field boş olamaz")
        if not indicators:
            raise ValueError("En az bir INDICATOR bölümü tanımlanmalıdır")
        if len({item.sira for item in indicators}) != len(indicators):
            raise ValueError("SIRA değerleri benzersiz olmalıdır")
        source_roots = {}
        for indicator in indicators:
            source = indicator.url if mode == "live" else indicator.test_file
            if source and source_roots.setdefault(source, indicator.root_tag) != indicator.root_tag:
                raise ValueError(f"Aynı kaynağa farklı XML kökleri atanamaz: {source}")
        return Settings(
            root=root, outputs=outputs, indicators=tuple(sorted(indicators, key=lambda item: item.sira)),
            timezone=timezone, interval_minutes=_integer(general, "interval_minutes", 1, 1440),
            timeout_seconds=_number(general, "timeout_seconds", 0.1, 600),
            max_retries=_integer(general, "max_retries", 0, 10),
            retry_delay_seconds=_number(general, "retry_delay_seconds", 0, 300),
            max_source_bytes=_integer(general, "max_source_bytes", 1024, 50_000_000),
            test_allow_nan=test_allow_nan,
        )
    except (KeyError, ValueError, InvalidOperation, IniError, ZoneInfoNotFoundError, OSError) as exc:
        raise ConfigError(f"Yapılandırma geçersiz: {exc}") from exc
