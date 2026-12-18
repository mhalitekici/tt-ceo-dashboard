"""Refresh validated definitions daily in Istanbul time."""

import hashlib
import json
from datetime import date, datetime, timedelta

from .client import FIELDS
from .errors import DashboardError
from .snapshot import decode
from .storage import _check_destination, atomic_state, file_lock

RETRY_INTERVAL = timedelta(minutes=5)

FX = dict(exchange="SPOT", marketSector="Currency", securityType="Cross", domain="FX", unit="Nominal")
STOCK = dict(exchange="BIST", marketSector="Equity", securityType="Stock", domain="BIST", market="MSPOT",
             currency="TRY", unit="Quantity")
GOLD = dict(domain="SPOT", marketSector="Currency", exchange="GrandBazaar", securityType="Cross")
IDENTITY = {
    "USDTRY": dict(FX, currency="TRY"), "EURTRY": dict(FX, currency="TRY"),
    "EURUSD": dict(FX, currency="USD"), "GAUTRY": dict(GOLD, currency="TRY", unit="GR"),
    "XU100": dict(exchange="BIST", domain="BIST", marketSector="Index", securityType="EquityIndex",
                  currency="TRY", unit="Nominal"),
    "TTKOM": STOCK, "TCELL": STOCK,
}
GROUPS = [
    (("USDTRY", "EURTRY", "EURUSD"), dict(exchange="SPOT", securityType="Cross", marketSector="Currency")),
    (("XU100",), dict(domain="BIST", exchange="BIST", marketSector="Index")),
    (("TTKOM", "TCELL"), dict(domain="BIST", exchange="BIST", marketSector="Equity",
                              securityType="Stock", market="MSPOT")),
    (("GAUTRY",), {"code": "GAUTRY"}),
]


def validate(mapping, required):
    if (not isinstance(mapping, dict) or mapping.get("fields") != FIELDS
            or not isinstance(mapping.get("symbols"), dict)):
        raise DashboardError("DEFINITION_ERROR", "Alan tanımları geçersiz")
    symbols = mapping["symbols"]
    for code, attrs in symbols.items():
        if code not in IDENTITY or attrs != IDENTITY[code]:
            raise DashboardError("DEFINITION_ERROR", "Sembol kimliği uyuşmuyor")
    missing = required - symbols.keys()
    if missing:
        raise DashboardError("DEFINITION_ERROR", "Eksik tanım: " + ",".join(sorted(missing)))


def select(rows, key, wanted):
    if not isinstance(rows, list) or not rows:
        raise DashboardError("DEFINITION_ERROR", "Tanım listesi geçersiz")
    selected = {}
    for row in rows:
        name = row.get(key) if isinstance(row, dict) else None
        if not isinstance(name, str) or name in selected:
            raise DashboardError("DEFINITION_ERROR", "Belirsiz tanım")
        if name in wanted:
            if key == "name":
                selected[name] = row.get("type")
            elif row.get("status") == "ACTIVE":
                selected[name] = {k: row.get(k) for k in IDENTITY[name]}
            else:
                raise DashboardError("DEFINITION_ERROR", "Pasif sembol")
    return selected


def fetch(client, wanted, required):
    client.details["definition_stage"] = "fields"
    fields = select(decode(client.definition()), "name", FIELDS)
    symbols = {}
    validate(dict(fields=fields, symbols=symbols), set())
    for codes, query in GROUPS:
        subset = wanted.intersection(codes)
        if subset:
            client.details["definition_stage"] = ",".join(sorted(subset))
            rows = decode(client.definition(dict(query, status="ACTIVE")))
            group = select(rows, "code", subset)
            validate(dict(fields=fields, symbols=group), required & subset)
            symbols.update(group)
    return dict(fields=fields, symbols=symbols)


def checksum(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def save(path, day, status, mapping, retry_at=None):
    payload = dict(day=day, status=status, mapping=mapping)
    if retry_at is not None:
        payload["retry_at"] = retry_at.isoformat()
    atomic_state(path, json.dumps(dict(payload=payload, sha256=checksum(payload))).encode())


def load_cache(path):
    if path.stat().st_size > 64_000:
        raise DashboardError("DEFINITION_ERROR", "Tanım önbelleği boyutu geçersiz")
    try:
        obj = decode(path.read_bytes())
        payload = obj["payload"]
        if not isinstance(payload, dict) or checksum(payload) != obj["sha256"]:
            raise ValueError
        day = payload["day"]
        status = payload["status"]
        mapping = payload["mapping"]
        if date.fromisoformat(day).isoformat() != day or status not in {
            "verified", "previous", "unavailable", "rejected"
        }:
            raise ValueError
        if "retry_at" in payload:
            retry_at = datetime.fromisoformat(payload["retry_at"])
            if retry_at.tzinfo is None or status not in {"previous", "unavailable"}:
                raise ValueError
            payload["retry_at"] = retry_at
    except (DashboardError, KeyError, TypeError, ValueError, RecursionError):
        raise DashboardError("DEFINITION_ERROR", "Tanım önbelleği bütünlüğü doğrulanamadı") from None
    if mapping is not None or status in {"verified", "previous"}:
        try:
            validate(mapping, set())
        except DashboardError as exc:
            raise DashboardError(exc.code, f"Tanım önbelleği geçersiz. {exc}") from None
    return payload


def definitions(client, *, now=None):
    s = client.settings
    current = datetime.now(s.timezone) if now is None else now
    current = (current.replace(tzinfo=s.timezone) if current.tzinfo is None
               else current.astimezone(s.timezone))
    day = current.date().isoformat()
    required = {i.symbol for i in s.indicators if i.required}
    wanted = {i.symbol for i in s.indicators}
    path = s.outputs.runtime / f"{s.environment}.definitions.json"
    with file_lock(s.outputs.runtime / "definitions.lock"):
        details = client.details
        _check_destination(path)
        try:
            previous = load_cache(path) if path.exists() else {}
        except DashboardError:
            details.update(definition_cache=True, definitions="invalid_cache")
            raise
        mapping = previous.get("mapping")
        status = previous.get("status")
        retry_at = previous.get("retry_at")
        if status:
            details["definition_cache_state"] = (
                "legacy_unavailable" if status == "unavailable" and retry_at is None else status
            )
        cooling_down = retry_at is not None and timedelta(0) < retry_at - current <= RETRY_INTERVAL
        daily_cache = status in {"verified", "previous", "rejected"} and retry_at is None and (
            previous["day"] == day or current.time() < s.refresh_time
        )
        if cooling_down or daily_cache:
            details.update(definition_cache=True, definitions=status)
            if cooling_down:
                details["definition_retry_at"] = retry_at.isoformat()
            if status == "unavailable":
                raise DashboardError("DEFINITION_ERROR", "Geçici tanım hatası. Yeniden deneme zamanı bekleniyor")
            if status == "rejected":
                raise DashboardError("DEFINITION_ERROR", "Tanım yenilemesi reddedildi. Sonraki günlük yenileme bekleniyor")
            validate(mapping, required)
            return mapping["symbols"]
        details.update(definition_cache=False, definitions="refreshing")
        # Keep the last complete cache on disk until the attempt has a known result.
        try:
            fresh = fetch(client, wanted, required)
            validate(fresh, required)
        except DashboardError as exc:
            details["definition_refresh_error"] = exc.code
            if exc.transient or exc.code in {"TIMEOUT", "RATE_LIMIT"}:
                finished = datetime.now(s.timezone) if now is None else current
                retry_at = finished + RETRY_INTERVAL
                details["definition_retry_at"] = retry_at.isoformat()
                # A known rejection remains blocking until a fresh mapping passes validation.
                can_fallback = status in {"verified", "previous"} and required <= mapping["symbols"].keys()
                status = "previous" if can_fallback else "unavailable"
            else:
                status, retry_at = "rejected", None
            save(path, day, status, mapping, retry_at)
            details["definitions"] = status
            if status != "previous":
                raise
        else:
            save(path, day, "verified", fresh)
            mapping = fresh
            details["definitions"] = "verified"
            details.pop("definition_stage", None)
        return mapping["symbols"]
