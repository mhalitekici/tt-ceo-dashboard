"""Bounded HTTP GET requests with per-source retries and technical results."""

import http.client
import logging
import ssl
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from config import Settings
from errors import DashboardError


@dataclass
class SourceResult:
    content: bytes | None
    details: dict
    error: DashboardError | None = None


def read_fixture(path: Path, max_bytes: int) -> SourceResult:
    start = time.perf_counter()
    details = {"type": "fixture", "path": str(path), "http_status": None,
               "retry_count": 0, "attempts": [], "output_code": "OK"}
    try:
        with path.open("rb") as handle:
            content = handle.read(max_bytes + 1)
        if len(content) > max_bytes:
            raise DashboardError("RTF_PARSE_ERROR", f"RTF boyut sınırı aşıldı: {path}")
        return SourceResult(content, details)
    except OSError as exc:
        error = DashboardError("FILE_READ_ERROR", f"Fixture okunamadı: {path}: {exc}")
        details["output_code"] = error.code
        details["error_message"] = str(error)
        return SourceResult(None, details, error)
    except DashboardError as exc:
        details["output_code"] = exc.code
        details["error_message"] = str(exc)
        return SourceResult(None, details, exc)
    finally:
        details["duration_ms"] = round((time.perf_counter() - start) * 1000)


def fetch_url(url: str, settings: Settings, logger: logging.Logger) -> SourceResult:
    start = time.perf_counter()
    details = {"type": "http", "url": url, "http_status": None,
               "retry_count": 0, "attempts": []}
    error = None
    for attempt in range(settings.max_retries + 1):
        attempt_start = time.perf_counter()
        status, retryable, content = None, False, None
        try:
            request = Request(url, headers={"Accept": "application/xml,text/xml", "User-Agent": "TT-CEO-Dashboard/1.0"})
            with urlopen(request, timeout=settings.timeout_seconds) as response:
                status = response.status
                details["final_url"] = response.geturl()
                content = response.read(settings.max_source_bytes + 1)
                if status != 200:
                    raise HTTPError(url, status, "HTTP 200 gerekli", response.headers, None)
                if len(content) > settings.max_source_bytes:
                    raise DashboardError("INVALID_VALUE", "HTTP yanıtı boyut sınırını aşıyor")
            error = None
        except HTTPError as exc:
            status = exc.code
            retryable = status in {408, 425, 429, 500, 502, 503, 504}
            error = DashboardError("HTTP_ERROR", f"HTTP {status}: {url}")
            exc.close()
        except TimeoutError as exc:
            retryable = True
            error = DashboardError("TIMEOUT", f"HTTP zaman aşımı: {url}: {exc}")
        except ssl.SSLCertVerificationError as exc:
            error = DashboardError("HTTP_ERROR", f"TLS sertifika doğrulaması başarısız: {url}: {exc}")
        except URLError as exc:
            is_timeout = isinstance(exc.reason, TimeoutError)
            retryable = not isinstance(exc.reason, (ssl.SSLCertVerificationError, ValueError))
            error = DashboardError("TIMEOUT" if is_timeout else "HTTP_ERROR", f"HTTP bağlantı hatası: {url}: {exc.reason}")
        except (ConnectionError, http.client.IncompleteRead, http.client.RemoteDisconnected) as exc:
            retryable = True
            error = DashboardError("HTTP_ERROR", f"HTTP bağlantısı kesildi: {url}: {exc}")
        except OSError as exc:
            retryable = True
            error = DashboardError("HTTP_ERROR", f"HTTP aktarım hatası: {url}: {exc}")
        except (ValueError, http.client.HTTPException) as exc:
            error = DashboardError("HTTP_ERROR", f"HTTP isteği geçersiz: {url}: {exc}")
        except DashboardError as exc:
            error = exc
        details["http_status"] = status
        details["retry_count"] = attempt
        details["attempts"].append({
            "attempt": attempt + 1, "http_status": status,
            "duration_ms": round((time.perf_counter() - attempt_start) * 1000),
            "output_code": error.code if error else "OK", "error_message": str(error) if error else "",
        })
        logger.info("source=%s attempt=%s http_status=%s code=%s", url, attempt + 1, status, error.code if error else "OK")
        if error is None or not retryable or attempt == settings.max_retries:
            break
        time.sleep(settings.retry_delay_seconds)
    details["duration_ms"] = round((time.perf_counter() - start) * 1000)
    details["error_message"] = str(error) if error else ""
    details["output_code"] = error.code if error else "OK"
    return SourceResult(content if error is None else None, details, error)
