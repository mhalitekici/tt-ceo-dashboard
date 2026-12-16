"""Daily Istanbul refresh. Persist only the validated subset and the attempt day."""

import hashlib
import json
from datetime import datetime

from .client import FIELDS, TRANSIENT
from .errors import DashboardError
from .snapshot import decode
from .storage import _check_destination, atomic_state, file_lock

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
    fields = select(decode(client.definition()), "name", FIELDS)
    symbols = {}
    validate(dict(fields=fields, symbols=symbols), set())
    for codes, query in GROUPS:
        subset = wanted.intersection(codes)
        if subset:
            rows = decode(client.definition(dict(query, status="ACTIVE")))
            group = select(rows, "code", subset)
            validate(dict(fields=fields, symbols=group), required & subset)
            symbols.update(group)
    return dict(fields=fields, symbols=symbols)


def checksum(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def save(path, day, status, mapping):
    payload = dict(day=day, status=status, mapping=mapping)
    atomic_state(path, json.dumps(dict(payload=payload, sha256=checksum(payload))).encode())


def definitions(client, *, now=None):
    s = client.settings
    now = now or datetime.now(s.timezone)
    day = now.date().isoformat()
    required = {i.symbol for i in s.indicators if i.required}
    wanted = {i.symbol for i in s.indicators}
    path = s.outputs.runtime / f"{s.environment}.definitions.json"
    with file_lock(s.outputs.runtime / "definitions.lock"):
        previous = {}
        _check_destination(path)
        if path.exists():
            if path.stat().st_size > 64_000:
                raise DashboardError("DEFINITION_ERROR", "Önbellek boyutu geçersiz")
            obj = decode(path.read_bytes())
            if (not isinstance(obj, dict) or not isinstance(obj.get("payload"), dict)
                    or checksum(obj["payload"]) != obj.get("sha256")):
                raise DashboardError("DEFINITION_ERROR", "Önbellek doğrulanamadı")
            previous = obj["payload"]
        mapping = previous.get("mapping")
        if previous.get("day") == day or (mapping and now.time() < s.refresh_time):
            client.details["definition_cache"] = True
            client.details["definitions"] = previous.get("status")
            validate(mapping, required)
            return mapping["symbols"]
        client.details["definition_cache"] = False
        # Write before the first network call, even on bootstrap or process death.
        save(path, day, "unavailable", None)
        try:
            fresh = fetch(client, wanted, required)
            validate(fresh, required)
        except DashboardError as exc:
            last = (client.details.get("http") or [{}])[-1].get("status")
            if not mapping or not (exc.code in {"TIMEOUT", "RATE_LIMIT"}
                                   or (exc.code == "HTTP_ERROR" and last in TRANSIENT | {None})):
                raise
            validate(mapping, required)
            status = "previous"
        else:
            status, mapping = "verified", fresh
        save(path, day, status, mapping)
        client.details["definitions"] = status
        return mapping["symbols"]
