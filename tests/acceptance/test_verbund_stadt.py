"""Verbundsuche per Stadt oder Bibliotheksname mit Bibliotheks-Cache."""

from __future__ import annotations

import json

from conftest import (
    REPO,
    base_routes,
    fixture,
    make_spec,
    parse_json_stdout,
    route,
    run_cli,
)

from fake_server import FakeServer


def _fallback_spec():
    routes = base_routes()
    routes.extend(
        [
            route(
                "GET",
                "/user-application/v2/auth/libraries",
                fixture("libraries_seite1.json"),
                query_contains="page=1",
            ),
            route(
                "GET",
                "/user-application/v2/auth/libraries",
                fixture("libraries_seite2.json"),
                query_contains="page=2",
            ),
        ]
    )
    return make_spec(routes)


def _all_library_requests(server):
    return [
        request
        for request in server.requests
        if request.path == "/user-application/v2/auth/libraries"
        and "onleiheIds" not in request.query
    ]


def test_verbuende_heilbronn_liest_alle_seiten_und_cached(workdir):
    with FakeServer(_fallback_spec(), REPO) as server:
        result = run_cli(
            workdir, server, ["verbuende", "heilbronn"], tty=True
        )
        assert result.returncode == 0, result.combined
        assert "Stadtbibliothek Heilbronn" in result.combined

        requests = _all_library_requests(server)
        assert any("page=1" in request.query for request in requests), requests
        assert any("page=2" in request.query for request in requests), requests

        cache = workdir.path / "cache" / "onleihe-cli" / "libraries.json"
        assert cache.is_file(), cache
        assert cache.stat().st_mode & 0o777 == 0o600
        assert cache.parent.stat().st_mode & 0o777 == 0o700
        cached = json.loads(cache.read_text(encoding="utf-8"))
        names = [item["name"] for item in cached["libraries"]]
        assert "Stadtbibliothek Heilbronn" in names
        assert "Stadtbücherei Mannheim" in names

        before = len(_all_library_requests(server))
        again = run_cli(workdir, server, ["verbund", "Heilbronn"], tty=True)
        assert again.returncode == 0, again.combined
        assert "Standard: Stadtbibliothek Heilbronn" in again.combined
        assert len(_all_library_requests(server)) == before, "Cache wurde nicht genutzt"


def test_verbund_mannheim_ohne_tty_exit_zwei_mit_kandidaten(workdir):
    with FakeServer(_fallback_spec(), REPO) as server:
        result = run_cli(workdir, server, ["verbund", "Mannheim"])
        assert result.returncode == 2, result.combined
        assert "Stadtbibliothek Mannheim" in result.combined
        assert "Stadtbücherei Mannheim" in result.combined
        assert "--bibliothek" in result.combined
        data = parse_json_stdout(result)
        assert data["exit"] == 2, data


def test_verbund_unbekannt_nennt_verbuende_mit_stadt(workdir):
    with FakeServer(_fallback_spec(), REPO) as server:
        result = run_cli(workdir, server, ["verbund", "xqzzv"])
        assert result.returncode == 1, result.combined
        assert "nicht gefunden" in result.combined.lower()
        assert "onleihe verbuende STADT (z. B. Heilbronn)" in result.combined


def test_fallback_laesst_leeren_verbundnamen_weg(workdir):
    with FakeServer(_fallback_spec(), REPO) as server:
        result = run_cli(workdir, server, ["verbund", "Heilbronn"])
        assert result.returncode == 0, result.combined
        standard = parse_json_stdout(result)["standard"]
        assert standard["bibliothek"] == "Stadtbibliothek Heilbronn"
        assert standard["ort"] == "Heilbronn"
        assert "verbund" not in standard, standard

        listing = run_cli(workdir, server, ["verbuende", "Heilbronn"])
        assert listing.returncode == 0, listing.combined
        bundles = parse_json_stdout(listing)["verbuende"]
        assert bundles and all("name" not in bundle for bundle in bundles), bundles

        tty_listing = run_cli(
            workdir, server, ["verbuende", "Heilbronn"], tty=True
        )
        assert tty_listing.returncode == 0, tty_listing.combined
        assert "unbekannt" not in tty_listing.combined.lower()
        assert "Stadtbibliothek Heilbronn" in tty_listing.combined
        assert "Heilbronn" in tty_listing.combined


def test_slug_heilbronnfranken_geht_weiter_wie_bisher(workdir):
    with FakeServer(_fallback_spec(), REPO) as server:
        result = run_cli(
            workdir,
            server,
            [
                "verbund",
                "heilbronnfranken",
                "--bibliothek",
                "Stadtbibliothek Heilbronn",
            ],
        )
        assert result.returncode == 0, result.combined
        data = parse_json_stdout(result)
        standard = data["standard"]
        assert standard["verbund"] == "Verbund Heilbronn"
        assert standard["onleihe_id"] == "6964fc789d468a92eb935aa1"
        assert standard["library_id"] == "6964fc789d468a92eb935aa2"
