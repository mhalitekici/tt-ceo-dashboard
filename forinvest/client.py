"""HTTPS only. One local Snapshot gate across manual and scheduled runs."""

import base64
import http.client
import math
import os
import ssl
import time
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from urllib.parse import urlencode, urlsplit

from .config import FIELD_URL, SYMBOL_URL, Settings, check_endpoint
from .errors import DashboardError
from .storage import _check_destination, atomic_state, file_lock

FIELDS = {"Code": "STRING", "Description": "STRING", "Last": "NUMBER",
          "DailyChangePercent": "NUMBER", "DateTime": "TIME", "PreviousClose": "NUMBER"}
TRANSIENT = {408, 425, 429, 500, 502, 503, 504}


def authorization(settings: Settings) -> str:
    prod = settings.environment == "PROD"
    prefix = "FORINVEST_PROD_" if prod else "FORINVEST_"
    keys = [prefix + k for k in ("USERNAME", "PASSWORD")]
    values = [os.getenv(k) for k in keys]
    path = settings.root / ".env"
    if not prod and values == [None, None]:
        try:
            _check_destination(path)
            pairs = {}
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                key, sep, value = line.partition("=")
                key, value = key.strip(), value.strip()
                if key in keys:
                    if not sep or key in pairs:
                        raise ValueError
                    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                        value = value[1:-1]
                    pairs[key] = value
            values = [pairs.get(k) for k in keys]
        except (OSError, ValueError):
            raise DashboardError("CREDENTIAL_ERROR", "TEST .env okunamadı") from None
    if (any(not s or any(ord(c) < 32 for c in s) for s in values) or ":" in values[0]
            or (prod and (path.exists() or os.getenv("FORINVEST_USERNAME") or os.getenv("FORINVEST_PASSWORD")))):
        raise DashboardError("CREDENTIAL_ERROR", "Ortam kimlik bilgileri eksik veya karışık")
    return "Basic " + base64.b64encode(":".join(values).encode()).decode("ascii")


@dataclass(frozen=True)
class Response:
    status: int
    body: bytes = b""
    retry_after: str = ""
    count: str = ""


def https_get(url, headers, timeout, limit):
    target = urlsplit(url)
    end = time.monotonic() + timeout
    connection = http.client.HTTPSConnection(target.hostname, timeout=timeout, context=ssl.create_default_context())
    try:
        # http.client never follows redirects or consults netrc.
        connection.connect()
        connection.sock.settimeout(max(0.001, end - time.monotonic()))
        connection.request("GET", target.path + ("?" + target.query if target.query else ""), headers=headers)
        response = connection.getresponse()
        data = bytearray()
        if response.status == 200:
            if response.length and response.length > limit:
                raise DashboardError("SIZE_LIMIT", "Yanıt çok büyük")
            while True:
                if time.monotonic() >= end:
                    raise TimeoutError
                if connection.sock:
                    connection.sock.settimeout(max(0.001, end - time.monotonic()))
                block = response.read1(min(65536, limit + 1 - len(data)))
                if not block:
                    if response.length:
                        raise http.client.IncompleteRead(b"")
                    break
                data.extend(block)
                if len(data) > limit:
                    raise DashboardError("SIZE_LIMIT", "Yanıt çok büyük")
        return Response(response.status, bytes(data), response.getheader("Retry-After", ""),
                        response.getheader("total-count", ""))
    finally:
        connection.close()


def retry_after(value, now):
    try:
        if value.isascii() and value.isdigit():
            return float(value) if len(value) < 309 else 1e308
        stamp = parsedate_to_datetime(value)
        if stamp.tzinfo:
            return max(0, stamp.timestamp() - now)
    except (ValueError, TypeError, OverflowError, OSError):
        pass
    return 0


class Client:
    def __init__(self, settings: Settings, details: dict, *, transport=None, clock=time.time,
                 monotonic=time.monotonic, sleep=time.sleep):
        self.settings, self.details = settings, details
        self.transport, self.clock, self.sleep = transport or https_get, clock, sleep
        self.monotonic, self.deadline = monotonic, monotonic() + 230
        self.retries = 0
        self.details["http"] = []
        self._auth = authorization(settings)

    def wait(self, delay):
        if self.monotonic() + delay >= self.deadline:
            raise DashboardError("TIMEOUT", "Çalışma süresi sınırı")
        if delay > 0:
            self.sleep(delay)

    def definition(self, query=None):
        url = SYMBOL_URL + "?" + urlencode(query) if query else FIELD_URL
        return self._get(url, {"Accept": "application/json"}, "symbol" if query else "field")

    def snapshot(self, codes):
        s = self.settings
        check_endpoint(s.environment, s.snapshot_url)
        headers = {"Authorization": self._auth, "company": "FOREKS", "resource": "default",
                   "platform": s.platform, "app-name": s.app_name, "app-version": s.app_version,
                   "Accept": "application/json"}
        query = urlencode({"code": ",".join(codes), "f": ",".join(s.fields)})
        with file_lock(s.outputs.runtime / "snapshot.lock"):
            return self._get(s.snapshot_url + "?" + query, headers, "snapshot")

    def _get(self, url, headers, service):
        s = self.settings
        gate = s.outputs.runtime / "next" if service == "snapshot" else None
        delay = 0
        for attempt in range(s.max_retries + 1):
            if gate:
                _check_destination(gate)
                if gate.exists():
                    until = float(gate.read_text(encoding="ascii"))
                    if not math.isfinite(until) or until <= 0:
                        raise DashboardError("RATE_LIMIT", "İstek zamanı geçersiz")
                    delay = max(delay, until - self.clock())
            self.wait(delay)
            if gate:
                atomic_state(gate, str(self.clock() + s.minimum_request_interval_seconds).encode())
            timeout = min(s.timeout_seconds, self.deadline - self.monotonic())
            if timeout <= 0:
                raise DashboardError("TIMEOUT", "Çalışma süresi sınırı")
            self.retries += int(attempt > 0)
            self.details["retries"] = self.retries
            event = {"service": service, "status": None}
            self.details["http"].append(event)
            delay = s.retry_delay_seconds
            retryable = True
            response = None
            try:
                response = self.transport(url, headers, timeout, s.max_source_bytes)
            except ssl.SSLError:
                raise DashboardError("TLS_ERROR", "TLS doğrulama hatası") from None
            except TimeoutError:
                error = DashboardError("TIMEOUT", "HTTP zaman aşımı")
            except (OSError, http.client.IncompleteRead):
                error = DashboardError("HTTP_ERROR", f"{service}: DNS veya ağ hatası", transient=True)
            except (http.client.HTTPException, ValueError):
                raise DashboardError("HTTP_ERROR", f"{service}: Geçersiz HTTP") from None
            else:
                status = response.status
                event["status"] = status
                if response.count.isascii() and response.count.isdigit() and len(response.count) <= 9:
                    event["total_count"] = int(response.count)
                if status == 429:
                    delay = max(delay, retry_after(response.retry_after, self.clock()))
                retryable = status in TRANSIENT
                code = {401: "AUTH_ERROR", 403: "ACCESS_DENIED", 429: "RATE_LIMIT",
                        204: "NO_DATA"}.get(status, "HTTP_ERROR")
                error = DashboardError(code, f"{service} HTTP {status}", transient=retryable)
            finally:
                # Also space from completion, even after a timeout or a final 429.
                if gate:
                    interval = max(s.minimum_request_interval_seconds, delay if event["status"] == 429 else 0)
                    atomic_state(gate, str(self.clock() + interval).encode())
            if response and response.status == 200:
                if len(response.body) > s.max_source_bytes:
                    raise DashboardError("SIZE_LIMIT", "Yanıt çok büyük")
                if self.monotonic() >= self.deadline:
                    raise DashboardError("TIMEOUT", "Çalışma süresi sınırı")
                return response.body
            if not retryable or attempt == s.max_retries or self.monotonic() + delay >= self.deadline:
                raise error
