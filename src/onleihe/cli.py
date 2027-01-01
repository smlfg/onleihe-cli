"""Kommandozeile für onleihe-cli."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
import time
import unicodedata
from functools import partial
from typing import Any, Callable
from urllib.parse import urlsplit

from . import __version__
from .api import (
    Api,
    AuthError,
    NotFoundError,
    OnleiheError,
    Response,
    SourceError,
    UsageError,
    author_name,
    availability,
    availability_text,
    decode_jwt,
    detail_from_response,
    format_date,
    hit_from_entry,
    language_code,
    limit_value,
    media_name,
    search_page_data,
    sort_spec,
    today,
    type_code,
)
from .storage import (
    clear_auth,
    config_lock,
    config_path,
    ensure_private_dir,
    load_cache,
    load_config,
    load_state,
    save_cache,
    save_config,
    save_state,
)

TOOL = "onleihe"
API = "onleihe"
ERROR_MESSAGES = {
    "already-reserved": ("Bereits vorgemerkt.", "onleihe konto zeigt die Position."),
    "max-number-of-reservations": (
        "Vormerklimit erreicht.",
        "onleihe konto prüfen und eine Vormerkung zurücknehmen.",
    ),
    "media-type-not-reservable": (
        "Dieser Medientyp ist nicht vormerkbar.",
        "Ein anderes Medium wählen.",
    ),
    "reservation-not-ready": (
        "Die Vormerkung ist noch nicht möglich.",
        "Später erneut versuchen.",
    ),
    "no-reservations-available": (
        "Keine Vormerkung verfügbar.",
        "Später erneut versuchen.",
    ),
    "already-lent": ("Bereits ausgeliehen.", "onleihe konto zeigt die Ausleihe."),
    "max-number-of-lends": (
        "Ausleihlimit erreicht.",
        "onleihe konto prüfen und ein Medium zurückgeben.",
    ),
    "not-logged-in": ("Login abgelaufen.", "onleihe login"),
}


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        raise UsageError(message, "onleihe --help")


def _add_json(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="JSON auf stdout ausgeben",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = Parser(prog=TOOL, description="Die Onleihe 3.0 im Terminal.")
    parser.add_argument(
        "--version",
        action="version",
        version=f"{TOOL} {__version__}",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        default=False,
        help="JSON auf stdout ausgeben",
    )
    subparsers = parser.add_subparsers(
        dest="command", required=True, parser_class=Parser
    )

    verbuende = subparsers.add_parser(
        "verbuende", help="Verbünde und Bibliotheken anzeigen"
    )
    verbuende.add_argument(
        "name", nargs="?", help="Name von Verbund, Stadt oder Bibliothek"
    )
    _add_json(verbuende)
    verbuende.set_defaults(handler=_cmd_verbuende)

    verbund = subparsers.add_parser(
        "verbund", help="Standard-Verbund und Standard-Bibliothek wählen"
    )
    verbund.add_argument("name", help="Name von Verbund, Stadt oder Bibliothek")
    verbund.add_argument(
        "--bibliothek", dest="bibliothek", help="Bibliothek per Name oder Nummer"
    )
    _add_json(verbund)
    verbund.set_defaults(handler=_cmd_verbund)

    suche = subparsers.add_parser("suche", help="Katalog durchsuchen")
    suche.add_argument("begriff", help="Suchbegriff")
    suche.add_argument(
        "--typ", help="ebook, eaudio, epaper oder evideo", default=None
    )
    suche.add_argument(
        "--verfuegbar", action="store_true", help="nur verfügbare Treffer"
    )
    suche.add_argument("--sprache", help="Sprachcode, z. B. de oder en", default=None)
    suche.add_argument("--autor", help="Autor-Filter", default=None)
    suche.add_argument(
        "--sortierung", help="neu, titel oder relevanz", default="relevanz"
    )
    suche.add_argument("--limit", help="maximale Trefferzahl (1..100)", default="20")
    _add_json(suche)
    suche.set_defaults(handler=_cmd_suche)

    zeige = subparsers.add_parser("zeige", help="Medium anzeigen")
    zeige.add_argument("kennung", help="Nummer aus der letzten Suche oder Produkt-ID")
    _add_json(zeige)
    zeige.set_defaults(handler=_cmd_zeige)

    konto = subparsers.add_parser("konto", help="Medienkonto lesen")
    _add_json(konto)
    konto.set_defaults(handler=_cmd_konto)

    merke = subparsers.add_parser("merke", help="Onleihe-Merkzettel verwalten")
    _add_json(merke)
    merke_sub = merke.add_subparsers(dest="merke_action", required=True, parser_class=Parser)

    merke_add = merke_sub.add_parser("add", help="Medium auf den Merkzettel setzen")
    merke_add.add_argument("ziel", help="Nummer der letzten Suche, Produkt-ID oder Titel")
    merke_add.add_argument("--confirm", action="store_true", help="Bestätigung für Agenten")
    _add_json(merke_add)
    merke_add.set_defaults(handler=_make_write_handler("merke add"))

    merke_list = merke_sub.add_parser("list", help="Merkzettel anzeigen")
    _add_json(merke_list)
    merke_list.set_defaults(handler=_cmd_merke_list)

    merke_remove = merke_sub.add_parser("remove", help="Medium vom Merkzettel entfernen")
    merke_remove.add_argument("ziel", help="Nummer aus merke list, Produkt-ID oder Titel")
    merke_remove.add_argument("--confirm", action="store_true", help="Bestätigung für Agenten")
    _add_json(merke_remove)
    merke_remove.set_defaults(handler=_make_write_handler("merke remove"))

    vormerken = subparsers.add_parser("vormerken", help="Medium vormerken")
    vormerken.add_argument(
        "ziel", help="Nummer aus der letzten Suche, Produkt-ID oder Titel"
    )
    vormerken.add_argument(
        "--confirm", action="store_true", help="Bestätigung für Agenten"
    )
    _add_json(vormerken)
    vormerken.set_defaults(handler=_make_write_handler("vormerken"))

    ausleihen = subparsers.add_parser("ausleihen", help="Medium ausleihen")
    ausleihen.add_argument(
        "ziel", help="Nummer aus der letzten Suche, Produkt-ID oder Titel"
    )
    ausleihen.add_argument(
        "--confirm", action="store_true", help="Bestätigung für Agenten"
    )
    _add_json(ausleihen)
    ausleihen.set_defaults(handler=_make_write_handler("ausleihen"))

    watch = subparsers.add_parser(
        "watch", help="Verfügbarkeit beobachteter Medien prüfen"
    )
    _add_json(watch)
    watch.set_defaults(handler=_cmd_watch_run)
    watch_sub = watch.add_subparsers(dest="watch_action", parser_class=Parser)

    watch_add = watch_sub.add_parser("add", help="Medium beobachten")
    watch_add.add_argument("ziel", help="Nummer, Produkt-ID oder Titel")
    _add_json(watch_add)
    watch_add.set_defaults(handler=_cmd_watch_add)

    watch_list = watch_sub.add_parser("list", help="Beobachtungen anzeigen")
    _add_json(watch_list)
    watch_list.set_defaults(handler=_cmd_watch_list)

    watch_remove = watch_sub.add_parser("remove", help="Beobachtung entfernen")
    watch_remove.add_argument("ziel", help="Nummer, Produkt-ID oder Titel")
    _add_json(watch_remove)
    watch_remove.set_defaults(handler=_cmd_watch_remove)

    login = subparsers.add_parser("login", help="Anmelden")
    login.add_argument(
        "aktion", nargs="?", choices=("refresh",), help="Gespeicherte Anmeldung erneuern"
    )
    login.add_argument("--verbund", help="Verbund oder Stadt per Namensteil")
    login.add_argument("--bibliothek", dest="bibliothek", help="Bibliothek per Name")
    _add_json(login)
    login.set_defaults(handler=_cmd_login)

    logout = subparsers.add_parser("logout", help="Anmeldung lokal löschen")
    _add_json(logout)
    logout.set_defaults(handler=_cmd_logout)

    return parser


def _api() -> Api:
    return Api()


def _json_out(data: dict[str, Any]) -> None:
    print(json.dumps(data, ensure_ascii=False))


def _text_out(lines: str | list[str]) -> None:
    if isinstance(lines, str):
        print(lines)
    else:
        print("\n".join(str(line) for line in lines))


def _finish(data: dict[str, Any], lines: str | list[str], as_json: bool) -> int:
    if as_json:
        _json_out(data)
    else:
        _text_out(lines)
    return 0


def _error(exc: OnleiheError, as_json: bool) -> int:
    if as_json:
        payload: dict[str, Any] = {"fehler": exc.message, "exit": exc.exit_code}
        if exc.hint:
            payload["hinweis"] = exc.hint
        _json_out(payload)
    else:
        print(f"Fehler: {exc.message}", file=sys.stderr)
        if exc.hint:
            print(f"Nächster Schritt: {exc.hint}", file=sys.stderr)
    return exc.exit_code


def _abort(as_json: bool, message: str) -> int:
    if as_json:
        _json_out({"fehler": message, "exit": 130, "hinweis": "onleihe --help"})
    else:
        print(f"\n{message}. Nichts gesendet.", file=sys.stderr)
    return 130


def _ask(prompt: str) -> str:
    sys.stderr.write(prompt)
    sys.stderr.flush()
    line = sys.stdin.readline()
    if line == "":
        raise EOFError()
    return line.rstrip("\r\n")


def _interactive() -> bool:
    return bool(sys.stdin.isatty())


def _context(config: dict[str, Any]) -> tuple[str, str]:
    token_data = decode_jwt(config.get("access_token"))
    oid = config.get("onleihe_id") or token_data.get("oid")
    lid = config.get("library_id") or token_data.get("lid")
    if not oid or not lid:
        raise UsageError(
            "Kein Verbund/Bibliothek gewählt.",
            "onleihe verbund NAME",
        )
    return str(oid), str(lid)


def _token_context(config: dict[str, Any]) -> tuple[str, str, str, str]:
    oid, lid = _context(config)
    token = str(config.get("access_token") or "")
    claims = decode_jwt(token)
    uid = str(claims.get("uid") or config.get("uid") or claims.get("sub") or "")
    pid = str(claims.get("pid") or config.get("pid") or "")
    return oid, lid, uid, pid


def _parse_domains(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        values = data
    elif isinstance(data, dict):
        values = data.get("content") or []
    else:
        values = []
    return [item for item in values if isinstance(item, dict) and item.get("onleiheId")]


def _resolve_domains(api: Api, name: str) -> list[dict[str, Any]]:
    domains = _resolve_domains_by_host(api, name)
    if domains:
        return domains
    return _resolve_domains_by_library(api, name)


def _resolve_domains_by_host(api: Api, name: str) -> list[dict[str, Any]]:
    raw = name.strip()
    if "://" in raw:
        parsed = urlsplit(raw)
        host = parsed.hostname or raw
    else:
        host = raw
    host = host.strip().strip("/").lower()
    if not host.endswith(".onleihe.de"):
        host = host + ".onleihe.de"
    response = api.request(
        "GET", "/management/v1/auth/domains", query={"host": host}
    )
    if response.status == 404:
        return []
    if response.status != 200:
        raise SourceError(
            f"Verbundsuche fehlgeschlagen (HTTP {response.status}).",
            "onleihe verbuende NAME erneut versuchen.",
        )
    return _parse_domains(response.json())


def _resolve_domains_by_library(api: Api, name: str) -> list[dict[str, Any]]:
    wanted = _fold_variants(name)
    libraries = [
        library
        for library in _all_libraries(api)
        if _library_matches(library, wanted)
    ]
    grouped: dict[str, list[dict[str, Any]]] = {}
    order: list[str] = []
    for library in libraries:
        oid = str(library.get("onleiheId") or "").strip()
        if not oid:
            continue
        if oid not in grouped:
            grouped[oid] = []
            order.append(oid)
        grouped[oid].append(library)
    if not order:
        raise NotFoundError(
            f"Verbund {name!r} nicht gefunden.",
            "onleihe verbuende STADT (z. B. Heilbronn)",
        )
    return [
        {
            "onleiheId": oid,
            "onleiheName": "",
            "host": None,
            "libraries": grouped[oid],
            "source": "library",
        }
        for oid in order
    ]


LIBRARY_CACHE = "libraries.json"
LIBRARY_CACHE_TTL = 24 * 60 * 60


def _cache_is_fresh(cached: dict[str, Any], base_url: str) -> bool:
    cached_base = cached.get("base_url")
    if cached_base and str(cached_base) != base_url:
        return False
    try:
        fetched_at = float(cached.get("fetched_at") or 0)
    except (TypeError, ValueError):
        return False
    return fetched_at > 0 and time.time() - fetched_at < LIBRARY_CACHE_TTL


def _all_libraries(api: Api) -> list[dict[str, Any]]:
    cached = load_cache(LIBRARY_CACHE)
    values = cached.get("libraries")
    if _cache_is_fresh(cached, api.base_url) and isinstance(values, list):
        return [item for item in values if isinstance(item, dict)]

    libraries: list[dict[str, Any]] = []
    seen: set[str] = set()
    page = 1
    total_pages = 1
    while page <= total_pages:
        response = api.request(
            "GET",
            "/user-application/v2/auth/libraries",
            query={"page": page, "size": 100},
        )
        if response.status != 200:
            raise SourceError(
                f"Bibliotheksliste nicht abrufbar (HTTP {response.status}).",
                "onleihe verbuende NAME erneut versuchen.",
            )
        data = response.json()
        if isinstance(data, dict):
            content = data.get("content") or []
            try:
                total_pages = max(1, int(data.get("totalPages") or 1))
            except (TypeError, ValueError):
                total_pages = 1
        elif isinstance(data, list):
            content = data
            total_pages = 1
        else:
            content = []
            total_pages = 1
        for item in content:
            if not isinstance(item, dict):
                continue
            key = str(item.get("id") or "")
            if not key:
                key = (
                    f'{item.get("onleiheId", "")}:'
                    f'{item.get("name", "")}:{item.get("postalCode", "")}'
                )
            if key in seen:
                continue
            seen.add(key)
            libraries.append(item)
        if page >= total_pages or not content:
            break
        page += 1
    save_cache(
        LIBRARY_CACHE,
        {
            "fetched_at": int(time.time()),
            "base_url": api.base_url,
            "libraries": libraries,
        },
    )
    return libraries


def _fold_variants(value: Any) -> tuple[str, ...]:
    text = str(value or "").strip().casefold()
    if not text:
        return ()
    text = text.replace("ß", "ss")
    expanded = text.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
    expanded_plain = "".join(
        char
        for char in unicodedata.normalize("NFKD", expanded)
        if not unicodedata.combining(char)
    )
    plain = "".join(
        char
        for char in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(char)
    )
    return tuple(
        dict.fromkeys(item for item in (expanded, expanded_plain, plain) if item)
    )


def _term_matches(value: Any, wanted: tuple[str, ...]) -> bool:
    if not wanted:
        return False
    return any(
        term in variant
        for variant in _fold_variants(value)
        for term in wanted
    )


def _library_matches(
    library: dict[str, Any], wanted: tuple[str, ...]
) -> bool:
    fields = [
        library.get("name"),
        library.get("city"),
        library.get("postalCode"),
        f'{library.get("name", "")} – {library.get("city", "")}',
    ]
    return any(_term_matches(field, wanted) for field in fields)


def _fetch_libraries(api: Api, oid: str) -> list[dict[str, Any]]:
    response = api.request(
        "GET",
        "/user-application/v2/auth/libraries",
        query={"onleiheIds": oid, "page": 1, "size": 100},
    )
    if response.status != 200:
        raise SourceError(
            f"Bibliotheksliste nicht abrufbar (HTTP {response.status}).",
            "onleihe verbund NAME erneut versuchen.",
        )
    data = response.json()
    if isinstance(data, dict):
        values = data.get("content") or []
    elif isinstance(data, list):
        values = data
    else:
        values = []
    return [item for item in values if isinstance(item, dict)]


def _normalize(value: Any) -> str:
    return str(value or "").strip().casefold()


def _find_libraries(
    libraries: list[dict[str, Any]], choice: str
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    raw = choice.strip()
    if raw.isdigit():
        index = int(raw) - 1
        if 0 <= index < len(libraries):
            return libraries[index], []
        return None, []
    wanted = _normalize(raw)
    for library in libraries:
        if str(library.get("id") or "") == raw:
            return library, []
    exact = [lib for lib in libraries if _normalize(lib.get("name")) == wanted]
    if len(exact) == 1:
        return exact[0], []
    if exact:
        return None, exact
    matches = [
        library
        for library in libraries
        if wanted in _normalize(library.get("name"))
        or wanted in _normalize(library.get("city"))
        or wanted
        in _normalize(f'{library.get("name", "")} – {library.get("city", "")}')
    ]
    if len(matches) == 1:
        return matches[0], []
    return None, matches


def _library_lines(libraries: list[dict[str, Any]]) -> list[str]:
    return [
        f'{number}) {library.get("name", "")} – {library.get("city", "")} '
        f'({library.get("id", "")})'
        for number, library in enumerate(libraries, start=1)
    ]


def _choose_library(
    libraries: list[dict[str, Any]], choice: str | None, *, prompt: str
) -> dict[str, Any]:
    if choice is None:
        if not _interactive():
            lines = _library_lines(libraries)
            preview = ", ".join(
                str(library.get("name")) for library in libraries[:5]
            )
            raise UsageError(
                "Bibliothek nicht gewählt. Verfügbar: "
                + (preview or "keine")
                + (" …" if len(libraries) > 5 else ""),
                "onleihe verbund NAME --bibliothek NAME  (oder im Terminal auswählen)",
            )
        choice = _ask(prompt)
    library, candidates = _find_libraries(libraries, choice)
    if library is not None:
        return library
    if candidates:
        if _interactive():
            sys.stderr.write("\n".join(_library_lines(candidates)) + "\n")
            sys.stderr.flush()
            answer = _ask("Auswahl (Nummer): ")
            selected, _ = _find_libraries(candidates, answer)
            if selected is not None:
                return selected
        preview = ", ".join(str(item.get("name")) for item in candidates[:8])
        raise UsageError(
            f"Bibliothek {choice!r} ist nicht eindeutig. Kandidaten: {preview}",
            "onleihe verbund NAME --bibliothek NAME",
        )
    raise UsageError(
        f"Bibliothek {choice!r} nicht gefunden.",
        "onleihe verbuende NAME zeigt alle Bibliotheken.",
    )


def _fallback_candidates(
    domains: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for domain in domains:
        libraries = domain.get("libraries") or []
        if not isinstance(libraries, list):
            continue
        for library in libraries:
            if isinstance(library, dict):
                candidates.append({"domain": domain, "library": library})
    return candidates


def _candidate_lines(candidates: list[dict[str, Any]]) -> list[str]:
    lines = []
    for number, candidate in enumerate(candidates, start=1):
        library = candidate["library"]
        domain = candidate["domain"]
        lines.append(
            f'{number}) {library.get("name", "")} – '
            f'{library.get("city", "")} ({domain.get("onleiheId", "")})'
        )
    return lines


def _candidate_for_library(
    candidates: list[dict[str, Any]], library: dict[str, Any]
) -> dict[str, Any]:
    for candidate in candidates:
        if candidate["library"] is library:
            return candidate
    wanted = str(library.get("id") or "")
    for candidate in candidates:
        if str(candidate["library"].get("id") or "") == wanted:
            return candidate
    return candidates[0]


def _choose_candidate(
    candidates: list[dict[str, Any]],
    choice: str | None,
    *,
    name: str,
) -> dict[str, Any]:
    libraries = [candidate["library"] for candidate in candidates]
    if choice is not None:
        library, matches = _find_libraries(libraries, choice)
        if library is not None:
            return _candidate_for_library(candidates, library)
        if matches:
            if _interactive():
                sys.stderr.write("\n".join(_candidate_lines(candidates)) + "\n")
                sys.stderr.flush()
                answer = _ask("Auswahl (Nummer): ")
                selected, _ = _find_libraries(matches, answer)
                if selected is not None:
                    return _candidate_for_library(candidates, selected)
            preview = ", ".join(str(item.get("name")) for item in matches)
            raise UsageError(
                f"Bibliothek {choice!r} ist nicht eindeutig. Kandidaten: {preview}",
                f"onleihe verbund {name} --bibliothek NAME",
            )
        raise UsageError(
            f"Bibliothek {choice!r} nicht gefunden.",
            f"onleihe verbuende {name} zeigt alle Bibliotheken.",
        )
    if len(candidates) == 1:
        return candidates[0]
    if _interactive():
        sys.stderr.write("\n".join(_candidate_lines(candidates)) + "\n")
        sys.stderr.flush()
        answer = _ask("Auswahl (Nummer): ")
        selected, _ = _find_libraries(libraries, answer)
        if selected is not None:
            return _candidate_for_library(candidates, selected)
        raise UsageError("Ungültige Auswahl.", "Auswahl als Nummer eingeben.")
    raise UsageError(
        "Bibliothek nicht gewählt. Kandidaten:\n"
        + "\n".join(_candidate_lines(candidates)),
        f"onleihe verbund {name} --bibliothek NAME",
    )


def _save_standard(
    domain: dict[str, Any], library: dict[str, Any], as_json: bool
) -> int:
    oid = str(domain.get("onleiheId") or "")
    lid = str(library.get("id") or "")
    if not lid:
        raise SourceError(
            "Die Bibliothek hat keine ID.",
            "onleihe verbuende NAME erneut ausführen.",
        )
    with config_lock():
        config = load_config()
        config.update(
            {
                "verbund": str(domain.get("onleiheName") or ""),
                "host": str(domain.get("host") or ""),
                "onleihe_id": oid,
                "library_id": lid,
                "library_name": str(library.get("name") or ""),
                "library_city": str(library.get("city") or ""),
            }
        )
        save_config(config)
    name = str(library.get("name") or "")
    verbund_name = str(domain.get("onleiheName") or "")
    host = domain.get("host") or None
    standard: dict[str, Any] = {
        "bibliothek": name,
        "ort": str(library.get("city") or ""),
        "onleihe_id": oid,
        "library_id": lid,
        "host": host,
    }
    if verbund_name:
        standard["verbund"] = verbund_name
    data = {"standard": standard}
    line = f"Standard: {name} – {verbund_name}" if verbund_name else f"Standard: {name}"
    return _finish(data, line, as_json)


def _cmd_verbuende(args: argparse.Namespace, as_json: bool) -> int:
    config = load_config()
    name = args.name or config.get("host") or config.get("verbund")
    if not name:
        raise UsageError(
            "Kein Verbund angegeben und kein Standard gespeichert.",
            "onleihe verbuende NAME",
        )
    api = _api()
    domains = _resolve_domains(api, str(name))
    bundles: list[dict[str, Any]] = []
    lines: list[str] = []
    for domain in domains:
        oid = str(domain.get("onleiheId"))
        matched = domain.get("libraries")
        if isinstance(matched, list):
            libraries = [item for item in matched if isinstance(item, dict)]
        else:
            libraries = _fetch_libraries(api, oid)
        host = domain.get("host") or None
        bundle: dict[str, Any] = {
            "host": host,
            "onleihe_id": oid,
            "bibliotheken": [
                {
                    "id": str(library.get("id") or ""),
                    "name": str(library.get("name") or ""),
                    "ort": str(library.get("city") or ""),
                }
                for library in libraries
            ],
        }
        verbund_name = str(domain.get("onleiheName") or "")
        if verbund_name:
            bundle["name"] = verbund_name
        bundles.append(bundle)
        if verbund_name:
            header = f"Verbund: {verbund_name} ({oid})"
            if host:
                header += f" – {host}"
            lines.append(header)
        lines.append(f"Bibliotheken ({len(libraries)}):")
        lines.extend("  " + line for line in _library_lines(libraries))
    return _finish({"verbuende": bundles}, lines, as_json)


def _cmd_verbund(args: argparse.Namespace, as_json: bool) -> int:
    api = _api()
    domains = _resolve_domains(api, args.name)
    if any(domain.get("source") == "library" for domain in domains):
        candidates = _fallback_candidates(domains)
        candidate = _choose_candidate(
            candidates, args.bibliothek, name=args.name
        )
        return _save_standard(
            candidate["domain"], candidate["library"], as_json
        )
    if len(domains) > 1:
        host = args.name.strip().lower()
        exact = [
            domain
            for domain in domains
            if str(domain.get("host", "")).lower().startswith(host)
        ]
        domain = exact[0] if exact else domains[0]
    else:
        domain = domains[0]
    oid = str(domain.get("onleiheId"))
    libraries = _fetch_libraries(api, oid)
    library = _choose_library(
        libraries,
        args.bibliothek,
        prompt="Bibliothek (Name oder Nummer): ",
    )
    return _save_standard(domain, library, as_json)


def _login_request(
    api: Api,
    oid: str,
    lid: str,
    username: str | None = None,
    password: str | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"onleiheId": oid, "libraryId": lid}
    if username is not None:
        body["username"] = username
    if password is not None:
        body["password"] = password
    response = api.request("POST", "/user-application/v1/auth/login", body=body)
    if response.status in {401, 403}:
        if username is None:
            raise SourceError(
                "Der Katalog verweigert den Gast-Zugriff.",
                "onleihe verbund NAME erneut auswählen.",
            )
        raise AuthError(
            "Anmeldung abgelehnt. Ausweisnummer und Passwort prüfen.",
            "onleihe login erneut ausführen.",
        )
    if response.status != 200:
        raise SourceError(
            f"Anmeldung fehlgeschlagen (HTTP {response.status}).",
            "Später erneut versuchen oder onleihe verbund NAME prüfen.",
        )
    data = response.json()
    if not isinstance(data, dict) or not data.get("accessToken"):
        raise SourceError(
            "Die Anmeldung lieferte kein Token.",
            "onleihe login erneut ausführen.",
        )
    return data


def _guest_token(api: Api, oid: str, lid: str) -> str:
    data = _login_request(api, oid, lid)
    return str(data["accessToken"])


def _token_expired(token: str) -> bool:
    expires = decode_jwt(token).get("exp")
    return isinstance(expires, (int, float)) and expires <= time.time()


def _refresh_session(api: Api, config: dict[str, Any]) -> str:
    with config_lock():
        current = load_config()
        if (
            not current.get("access_token")
            or current.get("username") != config.get("username")
            or _token_context(current) != _token_context(config)
        ):
            raise AuthError("Die Anmeldung wurde zwischenzeitlich geändert.")
        token = str(current["access_token"])
        if token == config["access_token"] or _token_expired(token):
            if not current.get("refresh_token"):
                raise AuthError("Login abgelaufen.")
            refresh = api.request(
                "POST",
                "/user-application/v1/auth/refresh",
                body={"token": current["refresh_token"]},
            )
            if refresh.status in {400, 401, 403}:
                raise AuthError("Login abgelaufen.")
            if refresh.status != 200:
                raise SourceError(
                    f"Die Anmeldung konnte nicht erneuert werden (HTTP {refresh.status}).",
                    "Später erneut versuchen.",
                )
            data = refresh.json()
            token = data.get("token") if isinstance(data, dict) else None
            if not isinstance(token, str) or not token.strip():
                raise SourceError(
                    "Die Erneuerung der Anmeldung lieferte kein gültiges Zugriffstoken.",
                    "onleihe login erneut ausführen.",
                )
            current["access_token"] = token
            save_config(current)
        config["access_token"] = token
    return token


def _access_denied(response: Response) -> bool:
    if response.status == 403:
        return True
    if response.status != 401 or not response.is_json:
        return False
    try:
        data = response.json()
    except SourceError:
        return False
    return isinstance(data, dict) and data.get("messageId") == "forbidden"


def _session_error(response: Response) -> AuthError:
    if _access_denied(response):
        return AuthError("Zugriff verweigert.", "Bibliothekskonto und Berechtigungen prüfen.")
    return AuthError("Login abgelaufen.")


def _session_request(
    api: Api, config: dict[str, Any], method: str, path: str, **kwargs: Any
) -> Response:
    token = str(config["access_token"])
    can_refresh = bool(config.get("refresh_token"))
    renewed = can_refresh and _token_expired(token)
    if renewed:
        token = _refresh_session(api, config)
    response = api.request(method, path, token=token, **kwargs)
    if (
        response.status == 401
        and can_refresh
        and not renewed
        and not _access_denied(response)
    ):
        token = _refresh_session(api, config)
        response = api.request(method, path, token=token, **kwargs)
    return response


def _fetch_my_account(request: Callable[..., Response], lid: str) -> dict[str, Any]:
    response = request("GET", f"/ui/v2/pages/library/{lid}/my-account")
    if response.status in {401, 403}:
        raise _session_error(response)
    if response.status != 200:
        raise SourceError(
            f"Das Konto ist nicht abrufbar (HTTP {response.status}).",
            "onleihe login erneut ausführen.",
        )
    data = response.json()
    if not isinstance(data, dict):
        raise SourceError(
            "Das Konto lieferte keine Daten.",
            "onleihe login erneut ausführen.",
        )
    return data


def _fetch_my_media(
    request: Callable[..., Response], oid: str, lid: str, uid: str, pid: str
) -> dict[str, Any]:
    response = request(
        "GET",
        "/ui/v2/pages/my-media",
        query={"userId": uid, "onleiheId": oid, "libraryId": lid, "profileId": pid},
    )
    if response.status in {401, 403}:
        raise _session_error(response)
    if response.status != 200:
        raise SourceError(
            f"Das Medienkonto ist nicht abrufbar (HTTP {response.status}).",
            "onleihe login erneut ausführen.",
        )
    data = response.json()
    if not isinstance(data, dict):
        raise SourceError(
            "Das Medienkonto lieferte keine Daten.",
            "onleihe login erneut ausführen.",
        )
    return data


def _cmd_login(args: argparse.Namespace, as_json: bool) -> int:
    api = _api()
    config = load_config()
    if args.aktion == "refresh":
        if args.verbund or args.bibliothek:
            raise UsageError(
                "login refresh verwendet die gespeicherte Bibliothek.", "onleihe login refresh"
            )
        if not (config.get("access_token") and config.get("username") and config.get("refresh_token")):
            raise AuthError("Keine erneuerbare Anmeldung gespeichert.")
        _refresh_session(api, config)
        return _finish({"status": "erneuert"}, "Anmeldung erneuert.", as_json)

    verbund_default = config.get("host") or config.get("verbund") or ""
    verbund_name = args.verbund
    if not verbund_name and _interactive():
        prompt = "Verbund oder Stadt (z. B. Heilbronn)"
        if verbund_default:
            prompt += f" [{verbund_default}]"
        verbund_name = _ask(prompt + ": ").strip()
    verbund_name = verbund_name or verbund_default
    if not verbund_name:
        raise UsageError(
            "Verbund fehlt.",
            "onleihe login --verbund NAME --bibliothek NAME",
        )
    domains = _resolve_domains(api, str(verbund_name))
    if (
        any(domain.get("source") == "library" for domain in domains)
        and len(domains) > 1
    ):
        candidate = _choose_candidate(
            _fallback_candidates(domains),
            args.bibliothek,
            name=str(verbund_name),
        )
        domain = candidate["domain"]
    else:
        domain = domains[0]
    oid = str(domain.get("onleiheId"))
    libraries = _fetch_libraries(api, oid)
    library_default = None
    if oid == config.get("onleihe_id"):
        library_default = config.get("library_id") or config.get("library_name")
    library_choice = args.bibliothek
    if not library_choice and _interactive():
        prompt = "Bibliothek (Name oder Nummer)"
        if library_default:
            prompt += f' [{config.get("library_name") or library_default}]'
        library_choice = _ask(prompt + ": ").strip()
    library = _choose_library(
        libraries,
        library_choice or library_default,
        prompt="Bibliothek (Name oder Nummer): ",
    )
    lid = str(library.get("id") or "")

    username = os.environ.get("ONLEIHE_USER")
    if username is None:
        if not _interactive():
            raise UsageError(
                "Ausweisnummer fehlt.",
                "ONLEIHE_USER setzen oder onleihe login im Terminal ausführen.",
            )
        previous = decode_jwt(config.get("access_token"))
        same_library = (
            oid == (previous.get("oid") or config.get("onleihe_id"))
            and lid == (previous.get("lid") or config.get("library_id"))
        )
        if same_library and config.get("username"):
            username = _ask("Ausweisnummer (Enter für gespeicherte Nummer): ").strip()
            username = username or str(config["username"])
        else:
            username = _ask("Ausweisnummer: ")
    password = os.environ.get("ONLEIHE_PASSWORD")
    if password is None:
        if not _interactive():
            raise UsageError(
                "Passwort fehlt.",
                "ONLEIHE_PASSWORD setzen oder onleihe login im Terminal ausführen.",
            )
        password = getpass.getpass("Passwort: ")

    data = _login_request(api, oid, lid, username, password)
    token = str(data["accessToken"])
    _fetch_my_account(partial(api.request, token=token), lid)
    claims = decode_jwt(token)
    config.update(
        {
            "verbund": str(domain.get("onleiheName") or ""),
            "host": str(domain.get("host") or ""),
            "onleihe_id": oid,
            "library_id": lid,
            "library_name": str(library.get("name") or ""),
            "library_city": str(library.get("city") or ""),
            "access_token": token,
            "refresh_token": str(data.get("refreshToken") or ""),
            "username": str(data.get("username") or username),
            "uid": str(claims.get("uid") or claims.get("sub") or ""),
            "pid": str(claims.get("pid") or ""),
        }
    )
    with config_lock():
        save_config(config)
    library_name = str(library.get("name") or "")
    out: dict[str, Any] = {
        "login": str(config.get("username") or username),
        "bibliothek": library_name,
    }
    verbund_name = str(domain.get("onleiheName") or "")
    if verbund_name:
        out["verbund"] = verbund_name
    return _finish(
        out,
        f'Login erfolgreich: {out["login"]} ({library_name})',
        as_json,
    )


def _cmd_logout(args: argparse.Namespace, as_json: bool) -> int:
    with config_lock():
        config = clear_auth(load_config())
        if config:
            save_config(config)
        else:
            try:
                config_path().unlink()
            except FileNotFoundError:
                pass
    return _finish({"status": "abgemeldet"}, "Abgemeldet.", as_json)


def _post_filters(typ: str | None, lang: str | None) -> list[dict[str, Any]]:
    filters: list[dict[str, Any]] = []
    if typ:
        filters.append(
            {
                "field": "mediaType",
                "values": [typ],
                "type": "TERMS",
                "operator": "OR",
            }
        )
    if lang:
        filters.append(
            {
                "field": "language",
                "values": [lang],
                "type": "TERMS",
                "operator": "OR",
            }
        )
    return filters


def _matches(
    hit: dict[str, Any],
    *,
    typ: str | None,
    lang: str | None,
    author: str | None,
    only_available: bool,
) -> bool:
    if typ and hit.get("media_code") != typ:
        return False
    if only_available and not hit.get("verfuegbar"):
        return False
    if lang:
        languages = [str(item).lower() for item in hit.get("sprache") or []]
        if lang.lower() not in languages:
            return False
    if author:
        if author.casefold() not in str(hit.get("autor") or "").casefold():
            return False
    return True


def _run_search(
    api: Api,
    config: dict[str, Any],
    term: str,
    *,
    typ: str | None = None,
    lang: str | None = None,
    author: str | None = None,
    only_available: bool = False,
    sort: list[dict[str, str]] | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    oid, lid = _context(config)
    size = min(100, max(limit, 20))
    offset = 0
    page_number = 1
    token = _guest_token(api, oid, lid)
    filters = _post_filters(typ, lang)
    seen: set[str] = set()
    hits: list[dict[str, Any]] = []
    iterations = 0
    while True:
        iterations += 1
        if iterations > 100:
            break
        body: dict[str, Any] = {
            "query": [
                {
                    "query": term,
                    "fields": [],
                    "isExact": False,
                    "operator": "AND",
                }
            ],
            "from": offset,
            "size": size,
            "userLanguage": "de",
        }
        if filters:
            body["postFilters"] = filters
        if sort:
            body["sort"] = sort
        response = api.request(
            "POST",
            f"/ui/v1/onleihe/{oid}/search",
            query={"libraryId": lid},
            body=body,
            token=token,
        )
        if response.status == 401:
            token = _guest_token(api, oid, lid)
            response = api.request(
                "POST",
                f"/ui/v1/onleihe/{oid}/search",
                query={"libraryId": lid},
                body=body,
                token=token,
            )
            if response.status == 401:
                raise SourceError(
                    "Der Katalog verweigert weiterhin den Zugriff (HTTP 401).",
                    "onleihe verbund NAME erneut auswählen.",
                )
        data = search_page_data(response)
        content = data.get("content") or []
        for entry in content:
            hit = hit_from_entry(entry, len(hits) + 1)
            if hit is None:
                continue
            if not _matches(
                hit,
                typ=typ,
                lang=lang,
                author=author,
                only_available=only_available,
            ):
                continue
            if hit["id"] in seen:
                continue
            seen.add(hit["id"])
            hit["nummer"] = len(hits) + 1
            hits.append(hit)
            if len(hits) >= limit:
                return hits
        total_pages = int(data.get("totalPages") or 0)
        current_page = int(data.get("page") or page_number)
        reported_size = int(data.get("size") or size)
        if not content:
            break
        if total_pages and current_page >= total_pages:
            break
        new_offset = current_page * reported_size
        if new_offset <= offset:
            new_offset = offset + max(1, reported_size)
        offset = new_offset
        page_number = current_page + 1
    return hits


def _search_text(hit: dict[str, Any]) -> str:
    author = f' – {hit["autor"]}' if hit.get("autor") else ""
    year = f', {hit["jahr"]}' if hit.get("jahr") else ""
    return (
        f'{hit["nummer"]}) {hit["titel"]}{author} '
        f'({hit.get("typ") or "Medium"}{year}) – '
        f'{availability_text(bool(hit.get("verfuegbar")), hit.get("wartezeit_tage"))}'
    )


def _save_last_search(term: str, hits: list[dict[str, Any]]) -> None:
    state = load_state()
    state["last_search"] = {"begriff": term, "treffer": hits}
    save_state(state)


def _cmd_suche(args: argparse.Namespace, as_json: bool) -> int:
    typ = type_code(args.typ) if args.typ else None
    lang = language_code(args.sprache) if args.sprache else None
    sort = sort_spec(args.sortierung)
    limit = limit_value(args.limit)
    config = load_config()
    hits = _run_search(
        _api(),
        config,
        args.begriff,
        typ=typ,
        lang=lang,
        author=args.autor,
        only_available=bool(args.verfuegbar),
        sort=sort,
        limit=limit,
    )
    _save_last_search(args.begriff, hits)
    if as_json:
        return _finish({"anzahl": len(hits), "treffer": hits}, "", True)
    if not hits:
        return _finish({"anzahl": 0, "treffer": []}, "Keine Treffer.", False)
    return _finish(
        {"anzahl": len(hits), "treffer": hits},
        [_search_text(hit) for hit in hits],
        False,
    )


def _fetch_detail(
    api: Api, oid: str, lid: str, product_id: str
) -> dict[str, Any]:
    token = _guest_token(api, oid, lid)
    response = api.request(
        "GET",
        f"/ui/v2/pages/product-details/{product_id}",
        query={"onleiheId": oid, "libraryId": lid},
        token=token,
    )
    if response.status == 401:
        token = _guest_token(api, oid, lid)
        response = api.request(
            "GET",
            f"/ui/v2/pages/product-details/{product_id}",
            query={"onleiheId": oid, "libraryId": lid},
            token=token,
        )
    if response.status in {301, 302, 303, 307, 308, 404, 410}:
        raise NotFoundError(
            f"Medium {product_id} nicht gefunden.",
            'onleihe suche "TITEL"',
        )
    if response.status >= 500:
        raise SourceError(
            f"Die Onleihe ist nicht erreichbar (HTTP {response.status}).",
            "Später erneut versuchen.",
        )
    if response.status != 200:
        raise SourceError(
            f"Detailabruf fehlgeschlagen (HTTP {response.status}).",
            'onleihe suche "TITEL"',
        )
    if not response.is_json:
        raise NotFoundError(
            f"Medium {product_id} nicht gefunden (Antwort ohne Mediumdaten).",
            'onleihe suche "TITEL"',
        )
    data = response.json()
    return detail_from_response(data)


def _detail_text(detail: dict[str, Any]) -> list[str]:
    lines = [
        f'Titel: {detail["titel"]}',
        f'Autor: {detail.get("autor") or "unbekannt"}',
        f'Verlag: {detail.get("verlag") or "unbekannt"}',
        f'Jahr: {detail.get("jahr") or "unbekannt"}',
        f'Medientyp: {detail.get("typ") or "unbekannt"}',
        "Verfügbarkeit: "
        + availability_text(
            bool(detail.get("verfuegbar")), detail.get("wartezeit_tage")
        ),
    ]
    if detail.get("beschreibung"):
        lines.append("")
        lines.append(str(detail["beschreibung"]))
    return lines


def _lookup_last_search(state: dict[str, Any], product_id: str) -> dict[str, Any] | None:
    last = state.get("last_search") or {}
    for hit in last.get("treffer") or []:
        if isinstance(hit, dict) and str(hit.get("id")) == product_id:
            return hit
    return None


def _lookup_watch(state: dict[str, Any], product_id: str) -> dict[str, Any] | None:
    for entry in state.get("watch") or []:
        if isinstance(entry, dict) and str(entry.get("id")) == product_id:
            return entry
    return None


def _is_product_id(value: str) -> bool:
    text = value.strip()
    return len(text) == 24 and all(char in "0123456789abcdefABCDEF" for char in text)


def _choose_from_hits(
    hits: list[dict[str, Any]], *, what: str
) -> dict[str, Any]:
    if len(hits) == 1:
        return hits[0]
    if not _interactive():
        raise UsageError(
            f"{len(hits)} Treffer für {what!r}. Bitte präzisieren.",
            f'onleihe suche "{what}"',
        )
    sys.stderr.write("\n".join(_search_text(hit) for hit in hits) + "\n")
    sys.stderr.flush()
    answer = _ask("Auswahl (Nummer): ")
    try:
        number = int(answer)
    except ValueError:
        raise UsageError("Ungültige Auswahl.", "Auswahl als Nummer eingeben.")
    if not 1 <= number <= len(hits):
        raise UsageError("Ungültige Auswahl.", "Auswahl als Nummer eingeben.")
    return hits[number - 1]


def _resolve_target(
    api: Api,
    config: dict[str, Any],
    target: str,
    *,
    need_detail: bool,
    action: str,
) -> dict[str, Any]:
    """Liefert mindestens id/titel/autor/typ; bei Bedarf auch Beschreibung."""
    state = load_state()
    raw = str(target).strip()
    if raw.isdigit() and len(raw) < 24:
        last = state.get("last_search") or {}
        hits = last.get("treffer") or []
        index = int(raw) - 1
        if not 0 <= index < len(hits):
            raise NotFoundError(
                "Keine passende Nummer in der letzten Suche.",
                'onleihe suche "TITEL"',
            )
        hit = dict(hits[index])
    elif _is_product_id(raw):
        hit = _lookup_last_search(state, raw) or _lookup_watch(state, raw) or {
            "id": raw,
            "titel": raw,
            "autor": "",
            "typ": "",
            "verfuegbar": None,
            "wartezeit_tage": None,
        }
    else:
        hits = _run_search(api, config, raw, limit=20)
        _save_last_search(raw, hits)
        if not hits:
            raise NotFoundError(
                f"Keine Treffer für {raw!r}.",
                f'onleihe suche "{raw}"',
            )
        hit = _choose_from_hits(hits, what=raw)
    if need_detail:
        try:
            detail = _fetch_detail(
                api,
                *_context(config),
                str(hit["id"]),
            )
        except NotFoundError:
            if raw.isdigit() or _is_product_id(raw):
                raise
            detail = {
                **hit,
                "verlag": "",
                "beschreibung": "",
                "reservierbar": False,
            }
        merged = {**hit, **detail}
        merged["id"] = str(detail.get("id") or hit.get("id"))
        return merged
    return hit


def _cmd_zeige(args: argparse.Namespace, as_json: bool) -> int:
    config = load_config()
    api = _api()
    detail = _resolve_target(
        api, config, args.kennung, need_detail=True, action="zeige"
    )
    if as_json:
        payload = {
            "id": detail.get("id"),
            "titel": detail.get("titel"),
            "autor": detail.get("autor") or "",
            "verlag": detail.get("verlag") or "",
            "jahr": detail.get("jahr"),
            "typ": detail.get("typ") or "",
            "verfuegbar": bool(detail.get("verfuegbar")),
            "wartezeit_tage": detail.get("wartezeit_tage"),
            "beschreibung": detail.get("beschreibung") or "",
        }
        return _finish(payload, "", True)
    return _finish({}, _detail_text(detail), False)


def _media_items(media: dict[str, Any], key: str) -> list[dict[str, Any]]:
    values = media.get(key) or []
    return [item for item in values if isinstance(item, dict)]


def _wishlist_entries(media: dict[str, Any]) -> list[dict[str, Any]]:
    wishlist = []
    for item in _media_items(media, "wishlist"):
        product = item.get("product") or {}
        wishlist.append(
            {
                "id": str(item.get("productId") or product.get("id") or ""),
                "titel": str(product.get("title") or ""),
                "autor": author_name(product),
                "typ": media_name(product.get("mediaType")),
            }
        )
    return wishlist


def _wishlist_target(media: dict[str, Any], value: str) -> dict[str, Any]:
    wishlist = _wishlist_entries(media)
    key = value.strip().casefold()
    if key.isdecimal() and len(key) < 24:
        index = int(key) - 1
        matches = wishlist[index : index + 1] if index >= 0 else []
    else:
        field = "id" if _is_product_id(key) else "titel"
        matches = [
            item for item in wishlist
            if key and key == item[field].casefold()
        ]
    if len(matches) > 1:
        raise UsageError(
            "Mehrere Einträge passen zu diesem Ziel.",
            "Merkzettelnummer aus onleihe merke list verwenden.",
        )
    if not matches or not matches[0]["id"]:
        raise NotFoundError(
            "Kein passender Eintrag auf dem Merkzettel.", "onleihe merke list"
        )
    return matches[0]


def _cmd_merke_list(args: argparse.Namespace, as_json: bool) -> int:
    config = load_config()
    if not config.get("access_token") or not config.get("username"):
        raise AuthError("Login fehlt – onleihe login.", "onleihe login")
    oid, lid, uid, pid = _token_context(config)
    if not (uid and pid):
        raise AuthError("Der Anmeldung fehlt die Benutzer- oder Profil-ID.")
    request = partial(_session_request, _api(), config)
    media = _fetch_my_media(request, oid, lid, uid, pid)
    wishlist = _wishlist_entries(media)
    lines = [
        f'{number}) {item["titel"] or item["id"]}'
        for number, item in enumerate(wishlist, start=1)
    ]
    return _finish({"merkzettel": wishlist}, lines or "Merkzettel ist leer.", as_json)


def _cmd_konto(args: argparse.Namespace, as_json: bool) -> int:
    config = load_config()
    if not config.get("access_token") or not config.get("username"):
        raise AuthError("Login fehlt – onleihe login.", "onleihe login")
    request = partial(_session_request, _api(), config)
    oid, lid, uid, pid = _token_context(config)
    account = _fetch_my_account(request, lid)
    media = _fetch_my_media(request, oid, lid, uid, pid)

    lends = []
    for item in _media_items(media, "lends"):
        product = item.get("product") or {}
        user = item.get("userInformation") or {}
        lend = user.get("lend") or {}
        lends.append(
            {
                "id": str(item.get("productId") or product.get("id") or ""),
                "titel": str(product.get("title") or ""),
                "autor": author_name(product),
                "typ": media_name(product.get("mediaType")),
                "rueckgabe": format_date(lend.get("endDate")),
            }
        )
    reservations = []
    for item in _media_items(media, "reservations"):
        product = item.get("product") or {}
        user = item.get("userInformation") or {}
        reservations.append(
            {
                "id": str(item.get("productId") or product.get("id") or ""),
                "titel": str(product.get("title") or ""),
                "autor": author_name(product),
                "typ": media_name(product.get("mediaType")),
                "position": user.get("positionInQueue"),
            }
        )
    wishlist = _wishlist_entries(media)
    library = (account.get("library") or {}).get("libraryName") or config.get(
        "library_name", ""
    )
    username = str(config.get("username") or "")
    max_lends = int((account.get("lend") or {}).get("max") or 0)
    max_reservations = int((account.get("reservation") or {}).get("max") or 0)
    data = {
        "konto": f"{username} – {library}",
        "ausgeliehen": lends,
        "vorgemerkt": reservations,
        "merkzettel": wishlist,
    }
    lines = [f"Konto: {username} – {library}", f"Ausgeliehen ({len(lends)}/{max_lends}):"]
    for number, item in enumerate(lends, start=1):
        date_part = f" – Rückgabe {item['rueckgabe']}" if item["rueckgabe"] else ""
        lines.append(f"  {number}) {item['titel']}{date_part}")
    lines.append(f"Vorgemerkt ({len(reservations)}/{max_reservations}):")
    for number, item in enumerate(reservations, start=1):
        position = (
            f" – Position {item['position']}"
            if item.get("position") is not None
            else ""
        )
        lines.append(f"  {number}) {item['titel']}{position}")
    lines.append(f"Merkzettel ({len(wishlist)}):")
    for number, item in enumerate(wishlist, start=1):
        lines.append(f"  {number}) {item['titel']}")
    return _finish(data, lines, as_json)


def _write_error(response: Response) -> OnleiheError:
    message_id = ""
    message = ""
    if response.is_json:
        try:
            data = response.json()
        except OnleiheError:
            data = {}
        if isinstance(data, dict):
            message_id = str(data.get("messageId") or "")
            message = str(data.get("message") or data.get("detail") or "")
    known = ERROR_MESSAGES.get(message_id)
    if known:
        exit_code = 4 if message_id == "not-logged-in" else 1
        return OnleiheError(known[0], exit_code, known[1])
    if response.status in {401, 403}:
        return _session_error(response)
    if response.status >= 500:
        return SourceError(
            f"Die Onleihe ist nicht erreichbar (HTTP {response.status}).",
            "Später erneut versuchen.",
        )
    if message_id or message:
        return OnleiheError(
            f"Die Quelle meldet: {message or message_id}",
            1,
            "onleihe konto prüfen und es später erneut versuchen.",
        )
    return SourceError(
        f"Die Aktion ist fehlgeschlagen (HTTP {response.status}).",
        "onleihe konto prüfen und es später erneut versuchen.",
    )


def _post_reservation(
    request: Callable[..., Response], oid: str, lid: str, uid: str, pid: str, product_id: str
) -> dict[str, Any]:
    response = request(
        "POST",
        f"/ui/v2/onleihe/{oid}/library/{lid}/user/{uid}/profiles/"
        f"{pid}/products/{product_id}/reservations",
        body={"automaticAcceptance": True},
    )
    if response.status not in {200, 201, 202}:
        raise _write_error(response)
    data = response.json()
    if not isinstance(data, dict):
        raise SourceError(
            "Die Vormerkung lieferte keine Daten.",
            "onleihe konto prüfen.",
        )
    if str(data.get("state") or "").upper() == "FAILED":
        raise _write_error(response)
    return data


def _post_lend(
    request: Callable[..., Response], oid: str, lid: str, uid: str, pid: str, product_id: str
) -> dict[str, Any]:
    response = request(
        "POST",
        f"/ui/v2/onleihe/{oid}/library/{lid}/users/{uid}/profiles/{pid}/lends",
        body={"productId": product_id},
    )
    if response.status not in {200, 201, 202}:
        raise _write_error(response)
    data = response.json()
    if not isinstance(data, dict):
        raise SourceError(
            "Die Ausleihe lieferte keine Daten.",
            "onleihe konto prüfen.",
        )
    if str(data.get("state") or "").upper() == "FAILED":
        raise _write_error(response)
    return data


def _preview(detail: dict[str, Any], action: str) -> dict[str, Any]:
    return {
        "aktion": action,
        "id": detail.get("id"),
        "titel": detail.get("titel"),
        "autor": detail.get("autor") or "",
        "typ": detail.get("typ") or "",
    }


def _cmd_write(
    action: str, args: argparse.Namespace, as_json: bool
) -> int:
    config = load_config()
    if not config.get("access_token") or not config.get("username"):
        raise AuthError("Login fehlt – onleihe login.", "onleihe login")
    api = _api()
    request = partial(_session_request, api, config)
    oid, lid, uid, pid = _token_context(config)
    if action in {"merke add", "merke remove"} and not (uid and pid):
        raise AuthError("Der Anmeldung fehlt die Benutzer- oder Profil-ID.")
    if action == "merke remove":
        media = _fetch_my_media(request, oid, lid, uid, pid)
        target = _wishlist_target(media, args.ziel)
    else:
        target = _resolve_target(
            api, config, args.ziel, need_detail=True, action=action
        )
    summary = (
        f'{target.get("titel")} – {target.get("autor") or "unbekannt"} '
        f'({target.get("typ") or "Medium"})'
    )
    preview_line = f'1) {summary}'

    if not args.confirm:
        if not _interactive():
            payload = {
                "vorschau": _preview(target, action),
                "fehler": "Bestätigung fehlt.",
                "exit": 2,
                "hinweis": f"onleihe {action} {args.ziel} --confirm",
            }
            if as_json:
                _json_out(payload)
            else:
                _text_out(preview_line)
                print(
                    "Nächster Schritt: "
                    f"onleihe {action} {args.ziel} --confirm",
                    file=sys.stderr,
                )
            return 2
        sys.stderr.write(preview_line + "\n")
        sys.stderr.flush()
        question = {
            "merke add": "Auf den Merkzettel setzen? [j/N] ",
            "merke remove": "Vom Merkzettel entfernen? [j/N] ",
            "vormerken": "Vormerkung verbindlich? [j/N] ",
            "ausleihen": "Ausleihe verbindlich? [j/N] ",
        }[action]
        answer = _ask(question)
        if answer.strip().lower() not in {"j", "ja"}:
            if as_json:
                _json_out({"status": "abgebrochen", "aktion": action})
            else:
                print("Abgebrochen, nichts gesendet.", file=sys.stderr)
            return 0

    product_id = str(target["id"])
    if action in {"merke add", "merke remove"}:
        path = f"/user-application/v1/users/{uid}/wishlists/default/items"
        if action == "merke remove":
            response = request("DELETE", f"{path}/{product_id}")
            message = f'Vom Merkzettel entfernt: {target["titel"]}'
        else:
            response = request(
                "POST",
                path,
                body={"profileId": pid, "productId": product_id, "isPinned": False},
            )
            message = f'Auf dem Merkzettel: {target["titel"]}'
        if not 200 <= response.status < 300:
            raise _write_error(response)
        data = {**_preview(target, action), "status": "bestaetigt"}
        return _finish(data, message, as_json)

    if action == "vormerken":
        result = _post_reservation(request, oid, lid, uid, pid, product_id)
        position = result.get("positionInQueue") or result.get("position")
        suffix = f" (Position {position})" if position is not None else ""
        message = f'Vormerkung bestätigt: {target.get("titel")}{suffix}'
        data = {
            "status": "bestaetigt",
            "aktion": "vormerken",
            "id": product_id,
            "titel": target.get("titel"),
            "position": position,
        }
    else:
        result = _post_lend(request, oid, lid, uid, pid, product_id)
        end_date = (
            result.get("endDate")
            or (result.get("lend") or {}).get("endDate")
            or (result.get("userInformation") or {}).get("lend", {}).get("endDate")
        )
        formatted = format_date(end_date)
        suffix = f" (Rückgabe {formatted})" if formatted else ""
        message = f'Ausleihe bestätigt: {target.get("titel")}{suffix}'
        data = {
            "status": "bestaetigt",
            "aktion": "ausleihen",
            "id": product_id,
            "titel": target.get("titel"),
            "rueckgabe": formatted or None,
        }
    return _finish(data, message, as_json)


def _make_write_handler(action: str) -> Callable:
    def handler(args: argparse.Namespace, as_json: bool) -> int:
        return _cmd_write(action, args, as_json)

    return handler


def _watch_key(entry: dict[str, Any]) -> str:
    return str(entry.get("id") or "")


def _cmd_watch_add(args: argparse.Namespace, as_json: bool) -> int:
    config = load_config()
    api = _api()
    target = _resolve_target(
        api, config, args.ziel, need_detail=False, action="watch add"
    )
    state = load_state()
    watches = [item for item in state.get("watch") or [] if isinstance(item, dict)]
    existing = next(
        (item for item in watches if _watch_key(item) == str(target["id"])), None
    )
    if existing is not None:
        existing.update(
            {
                "titel": target.get("titel") or existing.get("titel"),
                "autor": target.get("autor") or existing.get("autor"),
                "typ": target.get("typ") or existing.get("typ"),
            }
        )
        status = "bereits beobachtet"
    else:
        watches.append(
            {
                "id": str(target["id"]),
                "titel": target.get("titel") or str(target["id"]),
                "autor": target.get("autor") or "",
                "typ": target.get("typ") or "",
                "verfuegbar": None,
            }
        )
        status = "beobachtet"
    state["watch"] = watches
    save_state(state)
    data = {
        "status": status,
        "id": str(target["id"]),
        "titel": target.get("titel") or str(target["id"]),
        "beobachtet": [_watch_entry(item) for item in watches],
    }
    return _finish(data, f'Beobachtet: {data["titel"]}', as_json)


def _watch_entry(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(entry.get("id") or ""),
        "titel": str(entry.get("titel") or ""),
        "autor": str(entry.get("autor") or ""),
        "typ": str(entry.get("typ") or ""),
        "verfuegbar": entry.get("verfuegbar"),
    }


def _cmd_watch_list(args: argparse.Namespace, as_json: bool) -> int:
    state = load_state()
    watches = [item for item in state.get("watch") or [] if isinstance(item, dict)]
    data = {"beobachtet": [_watch_entry(item) for item in watches]}
    if not watches:
        return _finish(data, "Keine Beobachtungen.", as_json)
    lines = [
        f'{number}) {item.get("titel") or item.get("id")}'
        for number, item in enumerate(watches, start=1)
    ]
    return _finish(data, lines, as_json)


def _cmd_watch_remove(args: argparse.Namespace, as_json: bool) -> int:
    state = load_state()
    watches = [item for item in state.get("watch") or [] if isinstance(item, dict)]
    raw = str(args.ziel).strip()
    target_id = raw
    if raw.isdigit() and len(raw) < 24:
        index = int(raw) - 1
        if 0 <= index < len(watches):
            target_id = str(watches[index].get("id") or "")
        else:
            last = (state.get("last_search") or {}).get("treffer") or []
            if 0 <= index < len(last):
                target_id = str(last[index].get("id") or "")
    remaining = [item for item in watches if _watch_key(item) != target_id]
    state["watch"] = remaining
    save_state(state)
    data = {
        "status": "entfernt" if len(remaining) != len(watches) else "nicht beobachtet",
        "id": target_id,
        "beobachtet": [_watch_entry(item) for item in remaining],
    }
    if as_json:
        return _finish(data, "", True)
    if len(remaining) != len(watches):
        return _finish(data, f"Entfernt: {target_id}", False)
    return _finish(data, "Nicht beobachtet, nichts zu entfernen.", False)


def _cmd_watch_run(args: argparse.Namespace, as_json: bool) -> int:
    config = load_config()
    state = load_state()
    watches = [item for item in state.get("watch") or [] if isinstance(item, dict)]
    api = _api()
    oid, lid = _context(config)
    new_available: list[dict[str, Any]] = []
    checked: list[dict[str, Any]] = []
    for entry in watches:
        product_id = str(entry.get("id") or "")
        if not product_id:
            continue
        detail = _fetch_detail(api, oid, lid, product_id)
        current = bool(detail.get("verfuegbar"))
        previous = entry.get("verfuegbar")
        entry.update(
            {
                "titel": detail.get("titel") or entry.get("titel"),
                "autor": detail.get("autor") or entry.get("autor"),
                "typ": detail.get("typ") or entry.get("typ"),
                "verfuegbar": current,
                "wartezeit_tage": detail.get("wartezeit_tage"),
            }
        )
        if current and previous is not True:
            new_available.append(_watch_entry(entry))
        checked.append(_watch_entry(entry))
    state["watch"] = watches
    save_state(state)
    if new_available:
        status = "neue verfügbar"
        lines = [f'jetzt verfügbar: {item["titel"]}' for item in new_available]
    else:
        status = "keine neuen"
        lines = ["keine neuen"]
    data = {
        "beobachtet": checked,
        "neu_verfuegbar": new_available,
        "status": status,
    }
    return _finish(data, lines, as_json)


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    json_requested = "--json" in arguments or not sys.stdout.isatty()
    try:
        parser = build_parser()
        args = parser.parse_args(arguments)
        as_json = bool(getattr(args, "json", False)) or not sys.stdout.isatty()
        handler = getattr(args, "handler", None)
        if handler is None:
            raise UsageError("Kein Unterkommando gewählt.", "onleihe --help")
        return int(handler(args, as_json))
    except KeyboardInterrupt:
        return _abort(json_requested, "Abgebrochen")
    except EOFError:
        return _abort(json_requested, "Eingabe beendet")
    except OnleiheError as exc:
        return _error(exc, json_requested)
    except BrokenPipeError:
        return 1
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 - niemals Traceback im Terminal
        return _error(
            SourceError(
                f"Unerwarteter Fehler: {type(exc).__name__}: {exc}",
                "Erneut versuchen oder onleihe --help ansehen.",
            ),
            json_requested,
        )
