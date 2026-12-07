"""Unit-Tests für Parser und Validierung der Onleihe-API."""

from __future__ import annotations

import base64
import json
from datetime import date
from pathlib import Path

import pytest

from onleihe.api import (
    NotFoundError,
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
    parse_date,
    search_page_data,
    sort_spec,
    today,
    type_code,
    wartezeit_tage,
    year_of,
)

FIXTURES = Path(__file__).parent / "fixtures" / "ux"


@pytest.fixture(autouse=True)
def _deterministic_today(monkeypatch):
    monkeypatch.setenv("ONLEIHE_HEUTE", "2026-12-06")


def fixture_json(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def response(status: int, data: dict | None = None) -> Response:
    body = json.dumps(data).encode("utf-8") if data is not None else b""
    return Response(status, "application/json", body, "https://example.test")


class TestValidation:
    def test_type_aliases(self):
        assert type_code("ebook") == "E_BOOK"
        assert type_code(" E-Audio ") == "E_AUDIO"
        assert type_code("EPAPER") == "E_PAPER"
        assert type_code("e-video") == "E_VIDEO"

    def test_invalid_type_is_usage_error(self):
        with pytest.raises(UsageError) as exc:
            type_code("buch")
        assert exc.value.exit_code == 2

    def test_language_aliases(self):
        assert language_code("de") == "ger"
        assert language_code("EN") == "eng"
        assert language_code("fra") == "fre"
        assert language_code("nld") == "dut"

    def test_language_accepts_three_letter_code(self):
        assert language_code("jpn") == "jpn"

    def test_invalid_language_is_usage_error(self):
        with pytest.raises(UsageError):
            language_code("deutsch")

    def test_sort_spec(self):
        assert sort_spec(None) is None
        assert sort_spec("relevanz") is None
        assert sort_spec("titel") == [{"field": "title", "order": "ASC"}]
        assert sort_spec("neu") == [
            {"field": "publicationDate", "order": "DESC"}
        ]

    def test_invalid_sort_is_usage_error(self):
        with pytest.raises(UsageError):
            sort_spec("preis")

    @pytest.mark.parametrize(("value", "expected"), [(None, 20), (1, 1), ("100", 100)])
    def test_limit_value(self, value, expected):
        assert limit_value(value) == expected

    @pytest.mark.parametrize("value", [0, 101, "viele", -1])
    def test_invalid_limit_is_usage_error(self, value):
        with pytest.raises(UsageError):
            limit_value(value)


class TestDatesAndStatus:
    def test_today_uses_test_override(self, monkeypatch):
        monkeypatch.setenv("ONLEIHE_HEUTE", "2026-12-06")
        assert today() == date(2026, 12, 6)

    def test_today_ignores_invalid_override(self, monkeypatch):
        monkeypatch.setenv("ONLEIHE_HEUTE", "kein-datum")
        assert isinstance(today(), date)

    def test_parse_and_format_date(self):
        assert parse_date("2026-12-20T10:00:00Z") == date(2026, 12, 20)
        assert format_date("2026-12-20T10:00:00Z") == "20.12.2026"
        assert parse_date("ungültig") is None
        assert format_date(None) == ""

    def test_wartezeit(self):
        assert wartezeit_tage("2026-12-20", today_value=date(2026, 12, 6)) == 14
        assert wartezeit_tage("2026-12-06", today_value=date(2026, 12, 6)) is None
        assert wartezeit_tage("2026-12-01", today_value=date(2026, 12, 6)) is None
        assert wartezeit_tage(None) is None

    def test_availability(self):
        status = fixture_json("detail_gesang.json")["status"]
        available, days = availability(status)
        assert available is False
        assert days == 40

    def test_unlimited_is_available(self):
        assert availability(
            {"availabilityInformation": {"unlimited": True}}
        ) == (True, None)

    def test_availability_text(self):
        assert availability_text(True, None) == "frei"
        assert availability_text(False, 40) == "nicht verfügbar, Wartezeit ca. 40 Tage"
        assert availability_text(False, None) == "nicht verfügbar"


class TestParsers:
    def test_media_name(self):
        assert media_name("E_BOOK") == "eBook"
        assert media_name(None) == ""
        assert media_name("UNBEKANNT") == "UNBEKANNT"

    def test_author_name_and_year(self):
        product = fixture_json("detail_gesang.json")["product"]
        assert author_name(product) == "Delia Owens"
        assert year_of(product) == 2019
        assert author_name({}) == ""
        assert year_of({}) is None

    def test_hit_from_entry(self):
        entry = fixture_json("suche_gesang_seite2.json")["content"][0]
        hit = hit_from_entry(entry, 7)
        assert hit is not None
        assert hit["nummer"] == 7
        assert hit["id"] == "67bc2159ce4aaa677b2f415a"
        assert hit["titel"] == "Moorlande"
        assert hit["autor"] == "Bonnie Jo Campbell"
        assert hit["typ"] == "eBook"
        assert hit["jahr"] == 2025
        assert hit["verfuegbar"] is True
        assert hit["wartezeit_tage"] is None
        assert hit["sprache"] == ["ger"]

    @pytest.mark.parametrize("entry", [None, "x", {}, {"product": {}}])
    def test_hit_from_entry_rejects_incomplete(self, entry):
        assert hit_from_entry(entry, 1) is None

    def test_hit_from_entry_requires_id(self):
        assert hit_from_entry({"product": {"title": "Ohne ID"}}, 1) is None

    def test_detail_from_response(self):
        detail = detail_from_response(fixture_json("detail_gesang.json"))
        assert detail["id"] == "67092f9be0c0253d151151e7"
        assert detail["titel"] == "Der Gesang der Flusskrebse"
        assert detail["verlag"] == "Carl Hanser Verlag GmbH & Co. KG"
        assert detail["jahr"] == 2019
        assert detail["typ"] == "eBook"
        assert detail["verfuegbar"] is False
        assert detail["wartezeit_tage"] == 40
        assert detail["reservierbar"] is True

    def test_detail_not_found(self):
        with pytest.raises(NotFoundError):
            detail_from_response(fixture_json("detail_nicht_gefunden.json"))

    def test_detail_source_message_is_source_error(self):
        with pytest.raises(SourceError):
            detail_from_response({"messageId": "other", "message": "Wartung"})

    def test_search_page_data_accepts_empty_result(self):
        data = search_page_data(response(200, fixture_json("suche_leer.json")))
        assert data["totalItems"] == 0
        assert data["content"] == []

    def test_search_page_data_rejects_source_hint(self):
        with pytest.raises(SourceError):
            search_page_data(response(200, fixture_json("suche_quelle_hinweis.json")))

    @pytest.mark.parametrize("status", [401, 500, 404])
    def test_search_page_data_rejects_http_errors(self, status):
        with pytest.raises(SourceError):
            search_page_data(response(status, {}))

    def test_search_page_data_rejects_invalid_json(self):
        with pytest.raises(SourceError):
            search_page_data(Response(200, "text/html", b"<html>", "https://x"))

    def test_decode_jwt(self):
        payload = {"userId": "u1", "exp": 123}
        encoded = base64.urlsafe_b64encode(
            json.dumps(payload).encode("utf-8")
        ).decode("ascii").rstrip("=")
        assert decode_jwt(f"x.{encoded}.y") == payload
        assert decode_jwt("kaputt") == {}
        assert decode_jwt(None) == {}
