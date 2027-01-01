"""HTTP-Client und Parser für die öffentliche Onleihe-3.0-Web-API.

Lesende Katalog- und Kontoabfragen sowie die im Interface beschriebenen
Schreibzugriffe für Merkzettel, Vormerkungen und Ausleihen. Keine Downloads,
keine DRM-Aufrufe.
Die Basis-URL ist über ``ONLEIHE_API_BASE_URL`` überschreibbar.
"""

from __future__ import annotations

import base64
import json
import os
import socket
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from http.client import HTTPConnection, HTTPSConnection
from typing import Any
from urllib.parse import urlencode, urlsplit

from . import __version__

USER_AGENT = (
    f"onleihe-cli/{__version__} "
    "(+https://github.com/smlfg/onleihe-cli)"
)
DEFAULT_BASE_URL = "https://api.onleihe.de"
REQUEST_INTERVAL = 1.0
TIMEOUT = 15.0

MEDIA_NAMES = {
    "E_BOOK": "eBook",
    "E_AUDIO": "eAudio",
    "E_PAPER": "ePaper",
    "E_VIDEO": "eVideo",
    "E_MUSIC": "eMusic",
    "E_MAGAZINE": "eMagazin",
    "E_LEARNING": "eLearning",
    "BUNDLE": "Bundle",
}

TYPE_ALIASES = {
    "ebook": "E_BOOK",
    "e-book": "E_BOOK",
    "eaudio": "E_AUDIO",
    "e-audio": "E_AUDIO",
    "epaper": "E_PAPER",
    "e-paper": "E_PAPER",
    "evideo": "E_VIDEO",
    "e-video": "E_VIDEO",
}

LANGUAGE_ALIASES = {
    "de": "ger",
    "ger": "ger",
    "en": "eng",
    "eng": "eng",
    "fr": "fre",
    "fre": "fre",
    "fra": "fre",
    "es": "spa",
    "spa": "spa",
    "it": "ita",
    "ita": "ita",
    "ru": "rus",
    "rus": "rus",
    "tr": "tur",
    "tur": "tur",
    "pl": "pol",
    "pol": "pol",
    "nl": "dut",
    "dut": "dut",
    "nld": "dut",
}


class OnleiheError(Exception):
    """Fachlicher Fehler mit Exit-Code und nächstem Schritt."""

    def __init__(self, message: str, exit_code: int = 1, hint: str | None = None):
        super().__init__(message)
        self.message = message
        self.exit_code = int(exit_code)
        self.hint = hint


class UsageError(OnleiheError):
    def __init__(self, message: str, hint: str | None = None):
        super().__init__(message, 2, hint or "onleihe --help")


class NotFoundError(OnleiheError):
    def __init__(self, message: str, hint: str | None = None):
        super().__init__(message, 1, hint or 'onleihe suche "TITEL"')


class SourceError(OnleiheError):
    def __init__(self, message: str, hint: str | None = None):
        super().__init__(message, 3, hint or "onleihe verbund NAME")


class AuthError(OnleiheError):
    def __init__(self, message: str, hint: str | None = None):
        super().__init__(message, 4, hint or "onleihe login")


@dataclass
class Response:
    status: int
    content_type: str
    body: bytes
    url: str

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", "replace")

    def json(self) -> Any:
        try:
            return json.loads(self.text)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SourceError(
                "Die Quelle lieferte kein gültiges JSON.",
                "Später erneut versuchen oder onleihe verbund NAME prüfen.",
            ) from exc

    @property
    def is_json(self) -> bool:
        return "json" in self.content_type.lower() or self.text.lstrip().startswith(
            ("{", "[")
        )


class Api:
    """Kleiner synchroner Client ohne externe Abhängigkeiten."""

    def __init__(
        self,
        base_url: str | None = None,
        *,
        timeout: float = TIMEOUT,
        interval: float = REQUEST_INTERVAL,
    ):
        value = (base_url or os.environ.get("ONLEIHE_API_BASE_URL") or "").strip()
        self.base_url = (value or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = max(1.0, float(timeout))
        self.interval = max(0.0, float(interval))
        self._last_request = 0.0

    def _target(self, path: str, query: dict[str, Any] | None) -> tuple[str, str, str]:
        parsed = urlsplit(self.base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise UsageError(
                f"Ungültige Basis-URL: {self.base_url!r}",
                "ONLEIHE_API_BASE_URL prüfen.",
            )
        full_path = (parsed.path.rstrip("/") + path) or path
        if query:
            encoded = urlencode(
                [(key, value) for key, value in query.items() if value is not None],
                doseq=True,
            )
            if encoded:
                full_path += "?" + encoded
        return parsed.scheme, parsed.hostname, full_path

    def request(
        self,
        method: str,
        path: str,
        *,
        query: dict[str, Any] | None = None,
        body: Any | None = None,
        token: str | None = None,
    ) -> Response:
        scheme, host, target = self._target(path, query)
        parsed = urlsplit(self.base_url)
        port = parsed.port
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
            "Connection": "close",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data: bytes | None = None
        if body is not None:
            try:
                data = json.dumps(body).encode("utf-8")
            except (TypeError, ValueError) as exc:
                raise UsageError("Interner Fehler beim Aufbau der Anfrage.") from exc
            headers["Content-Type"] = "application/json; charset=utf-8"

        wait = self.interval - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        try:
            if scheme == "https":
                connection: HTTPConnection = HTTPSConnection(
                    host, port, timeout=self.timeout
                )
            else:
                connection = HTTPConnection(host, port, timeout=self.timeout)
            try:
                connection.request(method.upper(), target, body=data, headers=headers)
                raw = connection.getresponse()
                payload = raw.read()
                response = Response(
                    status=int(raw.status),
                    content_type=raw.getheader("Content-Type", ""),
                    body=payload,
                    url=f"{scheme}://{host}{target}",
                )
            finally:
                connection.close()
        except (socket.timeout, TimeoutError) as exc:
            raise SourceError(
                "Zeitüberschreitung bei der Onleihe. Später erneut versuchen.",
                f"Verbindung prüfen und onleihe verbund NAME erneut ausführen.",
            ) from exc
        except (OSError, ValueError) as exc:
            raise SourceError(
                f"Netzwerkfehler: {exc}",
                "ONLEIHE_API_BASE_URL und die Internetverbindung prüfen.",
            ) from exc
        finally:
            self._last_request = time.monotonic()
        return response


def media_name(code: str | None) -> str:
    if not code:
        return ""
    return MEDIA_NAMES.get(str(code), str(code))


def type_code(value: str) -> str:
    key = value.strip().lower()
    code = TYPE_ALIASES.get(key)
    if not code:
        allowed = "ebook, eaudio, epaper, evideo"
        raise UsageError(
            f"Ungültiger Medientyp {value!r}. Erlaubt: {allowed}.",
            f"onleihe suche BEGRIFF --typ ebook  (erlaubt: {allowed})",
        )
    return code


def language_code(value: str) -> str:
    key = value.strip().lower()
    if key in LANGUAGE_ALIASES:
        return LANGUAGE_ALIASES[key]
    if len(key) == 3 and key.isalpha():
        return key
    allowed = "de, en, fr, es, it, ru, tr, pl, nl"
    raise UsageError(
        f"Ungültiger Sprachcode {value!r}. Erlaubt: {allowed}.",
        f"onleihe suche BEGRIFF --sprache de  (erlaubt: {allowed})",
    )


def sort_spec(value: str | None) -> list[dict[str, str]] | None:
    key = (value or "relevanz").strip().lower()
    if key == "relevanz":
        return None
    if key == "titel":
        return [{"field": "title", "order": "ASC"}]
    if key == "neu":
        return [{"field": "publicationDate", "order": "DESC"}]
    allowed = "neu, titel, relevanz"
    raise UsageError(
        f"Ungültige Sortierung {value!r}. Erlaubt: {allowed}.",
        f"onleihe suche BEGRIFF --sortierung titel  (erlaubt: {allowed})",
    )


def limit_value(value: int | str | None) -> int:
    if value is None:
        return 20
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise UsageError(
            f"Ungültiges Limit {value!r}. Erlaubt: 1 bis 100.",
            "onleihe suche BEGRIFF --limit 20",
        )
    if not 1 <= number <= 100:
        raise UsageError(
            f"Ungültiges Limit {number}. Erlaubt: 1 bis 100.",
            "onleihe suche BEGRIFF --limit 20",
        )
    return number


def today() -> date:
    raw = os.environ.get("ONLEIHE_HEUTE")
    if raw:
        try:
            return date.fromisoformat(raw.strip()[:10])
        except ValueError:
            pass
    return datetime.now(timezone.utc).date()


def parse_date(value: Any) -> date | None:
    if not value:
        return None
    text = str(value)
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def format_date(value: Any) -> str:
    parsed = parse_date(value)
    return parsed.strftime("%d.%m.%Y") if parsed else ""


def wartezeit_tage(next_date: Any, *, today_value: date | None = None) -> int | None:
    parsed = parse_date(next_date)
    if parsed is None:
        return None
    days = (parsed - (today_value or today())).days
    return days if days > 0 else None


def author_name(product: dict[str, Any]) -> str:
    authors = product.get("authors") or []
    parts: list[str] = []
    for author in authors:
        if not isinstance(author, dict):
            continue
        first = str(author.get("firstName") or "").strip()
        last = str(author.get("lastName") or "").strip()
        name = " ".join(part for part in (first, last) if part).strip()
        if name:
            parts.append(name)
    return ", ".join(parts)


def year_of(product: dict[str, Any]) -> int | None:
    parsed = parse_date(product.get("publicationDate"))
    return parsed.year if parsed else None


def availability(status: dict[str, Any]) -> tuple[bool, int | None]:
    info = (status or {}).get("availabilityInformation") or {}
    available = bool(info.get("isAvailable")) or bool(info.get("unlimited"))
    if available:
        return True, None
    return False, wartezeit_tage((status or {}).get("nextAvailabilityDate"))


def availability_text(available: bool, days: int | None) -> str:
    if available:
        return "frei"
    if days is not None:
        return f"nicht verfügbar, Wartezeit ca. {days} Tage"
    return "nicht verfügbar"


def hit_from_entry(entry: Any, number: int) -> dict[str, Any] | None:
    if not isinstance(entry, dict):
        return None
    product = entry.get("product")
    if not isinstance(product, dict) or not product:
        return None
    product_id = (
        entry.get("productId")
        or product.get("id")
        or product.get("productId")
    )
    if not product_id:
        return None
    status = entry.get("status") or {}
    available, days = availability(status)
    return {
        "nummer": number,
        "id": str(product_id),
        "titel": str(product.get("title") or "Ohne Titel"),
        "autor": author_name(product),
        "typ": media_name(product.get("mediaType")),
        "media_code": str(product.get("mediaType") or ""),
        "jahr": year_of(product),
        "verfuegbar": available,
        "wartezeit_tage": days,
        "sprache": [
            str(item)
            for item in (product.get("language") or [])
            if item is not None
        ],
    }


def detail_from_response(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise NotFoundError("Medium nicht gefunden.")
    product = data.get("product")
    if not isinstance(product, dict) or not product:
        message_id = data.get("messageId")
        message = data.get("message") or data.get("detail")
        if message_id == "product-not-found":
            raise NotFoundError("Medium nicht gefunden.")
        if message or message_id:
            raise SourceError(
                f"Die Quelle meldet: {message or message_id}",
                'Suche erneut mit onleihe suche "TITEL".',
            )
        raise NotFoundError("Medium nicht gefunden.")
    product_id = (
        data.get("productId")
        or product.get("id")
        or product.get("productId")
    )
    if not product_id:
        raise NotFoundError("Medium nicht gefunden.")
    status = data.get("status") or {}
    available, days = availability(status)
    return {
        "id": str(product_id),
        "titel": str(product.get("title") or "Ohne Titel"),
        "autor": author_name(product),
        "verlag": str(product.get("publisher") or ""),
        "jahr": year_of(product),
        "typ": media_name(product.get("mediaType")),
        "media_code": str(product.get("mediaType") or ""),
        "verfuegbar": available,
        "wartezeit_tage": days,
        "beschreibung": str(product.get("content") or ""),
        "reservierbar": bool(status.get("reservable")),
    }


def search_page_data(response: Response) -> dict[str, Any]:
    if response.status == 401:
        raise SourceError(
            "Der Katalog verweigert den Zugriff (HTTP 401).",
            "onleihe verbund NAME erneut auswählen.",
        )
    if response.status >= 500:
        raise SourceError(
            f"Die Onleihe ist nicht erreichbar (HTTP {response.status}).",
            "Später erneut versuchen.",
        )
    if response.status != 200:
        raise SourceError(
            f"Suche fehlgeschlagen (HTTP {response.status}).",
            "onleihe verbund NAME prüfen und erneut suchen.",
        )
    data = response.json()
    if not isinstance(data, dict):
        raise SourceError(
            "Die Quelle lieferte keine Suchdaten.",
            "Suche einschränken oder onleihe verbund NAME prüfen.",
        )
    if "content" not in data or "totalItems" not in data:
        message = (
            data.get("message")
            or data.get("detail")
            or data.get("title")
            or data.get("messageId")
            or "Antwort ohne Suchdaten"
        )
        raise SourceError(
            f"Die Quelle meldet statt Treffern: {message}",
            "Suche einschränken oder onleihe verbund NAME prüfen.",
        )
    return data


def decode_jwt(token: str | None) -> dict[str, Any]:
    if not token or token.count(".") < 2:
        return {}
    payload = token.split(".")[1]
    payload += "=" * (-len(payload) % 4)
    try:
        raw = base64.urlsafe_b64decode(payload.encode("ascii"))
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, dict) else {}
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
