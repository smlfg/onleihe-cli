"""Unit-Tests für Fehlerzuordnung der CLI-Helfer."""

from __future__ import annotations

import base64
import json

import pytest

from onleihe.api import AuthError, Response, SourceError
from onleihe import cli
from onleihe.cli import _guest_token, _login_request, _matches, _post_filters
from onleihe.storage import load_config, save_config


class FakeApi:
    def __init__(self, status: int):
        self.status = status

    def request(self, *args, **kwargs):
        return Response(self.status, "application/json", b"{}", "https://x")


def test_guest_token_rejection_is_source_error():
    with pytest.raises(SourceError) as exc:
        _guest_token(FakeApi(401), "oid", "lid")
    assert exc.value.exit_code == 3


def test_user_login_rejection_is_auth_error():
    with pytest.raises(AuthError) as exc:
        _login_request(FakeApi(401), "oid", "lid", "user", "secret")
    assert exc.value.exit_code == 4


@pytest.mark.parametrize("fall", ["401", "abgelaufen", "parallel erneuert"])
def test_konto_verwendet_ein_erneuertes_token(monkeypatch, tmp_path, fall):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    token_alt = "alt" if fall != "abgelaufen" else "synthetisch.eyJleHAiOjB9.test"
    save_config({
        "username": "testausweis", "onleihe_id": "oid", "library_id": "lid",
        "uid": "uid", "pid": "pid", "access_token": token_alt, "refresh_token": "refresh",
    })
    requests = []

    def request(method, path, *, token=None, body=None, query=None):
        requests.append((method, path, token, body))
        if token == token_alt and fall == "parallel erneuert":
            save_config({**load_config(), "access_token": "neu"})
        status, payload = (401, b"{}") if token == token_alt else (200, b"{}")
        if path.endswith("/auth/refresh"):
            status, payload = 200, b'{"token":"neu"}'
        return Response(status, "application/json", payload, "https://x")

    api = FakeApi(0)
    monkeypatch.setattr(api, "request", request)
    monkeypatch.setattr(cli, "_api", lambda: api)
    assert cli.main(["konto", "--json"]) == 0
    assert cli.main(["merke", "list", "--json"]) == 0
    expected = []
    if fall != "abgelaufen":
        expected.append(("GET", "/ui/v2/pages/library/lid/my-account", token_alt, None))
    if fall != "parallel erneuert":
        expected.append(("POST", "/user-application/v1/auth/refresh", None, {"token": "refresh"}))
    assert requests == expected + [
        ("GET", "/ui/v2/pages/library/lid/my-account", "neu", None),
        ("GET", "/ui/v2/pages/my-media", "neu", None),
        ("GET", "/ui/v2/pages/my-media", "neu", None),
    ]
    assert load_config()["refresh_token"] == "refresh"


@pytest.mark.parametrize("status, payload, erwartete_aufrufe, fehler", [
    (401, b"{}", 2, "Login abgelaufen."),
    (401, b'{"messageId":"forbidden"}', 1, "Zugriff verweigert."),
    (403, b"{}", 1, "Zugriff verweigert."),
])
def test_authentifizierungsfehler(monkeypatch, tmp_path, capsys, status, payload, erwartete_aufrufe, fehler):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    config = {
        "username": "testausweis", "onleihe_id": "oid", "library_id": "lid",
        "access_token": "alt", "refresh_token": "refresh",
    }
    save_config(config)
    api = FakeApi(status)
    requests = []
    def request(*args, **kwargs):
        requests.append(args)
        return Response(status, "application/json", payload, "https://x")

    monkeypatch.setattr(api, "request", request)
    monkeypatch.setattr(cli, "_api", lambda: api)
    assert cli.main(["konto", "--json"]) == 4
    assert json.loads(capsys.readouterr().out)["fehler"] == fehler
    assert len(requests) == erwartete_aufrufe
    assert load_config() == config


def test_login_ersetzt_alte_benutzer_und_profil_id(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("ONLEIHE_USER", "neu")
    monkeypatch.setenv("ONLEIHE_PASSWORD", "synthetisch")
    save_config({"username": "alt", "uid": "uid-alt", "pid": "pid-alt"})
    payload = base64.urlsafe_b64encode(b'{"uid":"uid-neu","pid":"pid-neu"}').decode()
    monkeypatch.setattr(cli, "_api", lambda: FakeApi(200))
    monkeypatch.setattr(cli, "_resolve_domains", lambda *_: [{"onleiheId": "oid"}])
    monkeypatch.setattr(cli, "_fetch_libraries", lambda *_: [{"id": "lid", "name": "Testbibliothek"}])
    monkeypatch.setattr(cli, "_login_request", lambda *_: {"accessToken": f"test.{payload}.test"})

    assert cli.main(["login", "--verbund", "Test", "--bibliothek", "Testbibliothek", "--json"]) == 0
    config = load_config()
    assert (config["uid"], config["pid"]) == ("uid-neu", "pid-neu")


def test_login_refresh_erneuert_token_ohne_anmeldedaten(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    config = {
        "username": "testausweis", "onleihe_id": "oid", "library_id": "lid",
        "access_token": "alt", "refresh_token": "refresh",
    }
    save_config(config)
    api = FakeApi(0)
    requests = []

    def request(method, path, *, body):
        requests.append((method, path, body))
        return Response(200, "application/json", b'{"token":"neu"}', "https://x")

    monkeypatch.setattr(api, "request", request)
    monkeypatch.setattr(cli, "_api", lambda: api)
    assert cli.main(["login", "refresh", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {"status": "erneuert"}
    assert requests == [("POST", "/user-application/v1/auth/refresh", {"token": "refresh"})]
    assert load_config() == {**config, "access_token": "neu"}


def test_post_filters_do_not_send_author_to_source():
    filters = _post_filters(None, None)
    assert filters == []
    fields = [entry["field"] for entry in _post_filters("E_BOOK", "ger")]
    assert "authors_fullName" not in fields


def test_author_filter_matches_partial_case_insensitive():
    hit = {"autor": "Delia Owens"}
    assert _matches(
        hit, typ=None, lang=None, author="owens", only_available=False
    )
    assert _matches(
        hit, typ=None, lang=None, author="DELIA OWENS", only_available=False
    )
    assert not _matches(
        hit, typ=None, lang=None, author="Campbell", only_available=False
    )
