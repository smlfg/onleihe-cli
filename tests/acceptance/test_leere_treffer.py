"""Leere Trefferliste ist eine Behauptung.

(a) Echte „keine Treffer“-Antwort der Quelle (`totalItems: 0`) ist Exit 0 mit
    `anzahl: 0`.
(b) Ein Quellhinweis im 200-Body statt Ergebnissen (hier der live belegte
    Fehlerumschlag `forbidden` mit HTTP 200) ist ein Fehler-Exit ungleich 0 mit
    nächstem Schritt und niemals `anzahl: 0`.
(c) Ein ungültiger Filterwert ist Exit 2 mit erlaubten Werten, keine leere
    Trefferliste.
Zusätzlich darf `watch` bei einem Quellhinweis nicht „keine neuen“ melden.
"""

from __future__ import annotations

import json

from conftest import (
    KNOWN_PRODUCT,
    REPO,
    base_routes,
    fixture,
    make_spec,
    parse_json_stdout,
    route,
    run_cli,
    setup_verbund,
)

from fake_server import FakeServer


def _search_spec(response: str, status: int = 200):
    routes = base_routes()
    routes.append(
        route(
            "POST",
            "/ui/v1/onleihe/6964fc789d468a92eb935aa1/search",
            response,
            status=status,
            query_contains="libraryId=6964fc789d468a92eb935aa2",
        )
    )
    return make_spec(routes)


def _detail_spec(response: str, status: int = 200):
    routes = base_routes()
    routes.append(
        route(
            "GET",
            f"/ui/v2/pages/product-details/{KNOWN_PRODUCT}",
            response,
            status=status,
        )
    )
    return make_spec(routes)


def test_echte_leere_suche_ist_exit_null(workdir):
    with FakeServer(_search_spec(fixture("suche_leer.json")), REPO) as server:
        setup = setup_verbund(workdir, server)
        assert setup.returncode == 0, setup.combined

        result = run_cli(
            workdir,
            server,
            ["suche", "zzqxjj nicht vorhanden 987654321", "--json"],
        )
        assert result.returncode == 0, result.combined
        data = parse_json_stdout(result)
        assert data["anzahl"] == 0, data
        assert data["treffer"] == [], data


def test_quellhinweis_statt_treffern_ist_kein_null_treffer(workdir):
    with FakeServer(_search_spec(fixture("suche_quelle_hinweis.json")), REPO) as server:
        setup = setup_verbund(workdir, server)
        assert setup.returncode == 0, setup.combined

        result = run_cli(
            workdir,
            server,
            ["suche", "Gesang der Flusskrebse", "--json"],
        )
        assert result.returncode != 0, result.combined
        assert '"anzahl": 0' not in result.combined
        data = parse_json_stdout(result)
        assert data.get("anzahl") != 0, data
        assert data.get("fehler"), data
        hinweis = str(data.get("hinweis", "")).lower()
        assert "onleihe" in hinweis or "suche" in hinweis, data


def test_ungueltiger_typ_ist_exit_zwei(workdir):
    with FakeServer(_search_spec(fixture("suche_leer.json")), REPO) as server:
        setup = setup_verbund(workdir, server)
        assert setup.returncode == 0, setup.combined

        result = run_cli(
            workdir,
            server,
            ["suche", "Gesang der Flusskrebse", "--typ", "pdf", "--json"],
        )
        assert result.returncode == 2, result.combined
        data = parse_json_stdout(result)
        assert data.get("anzahl") is None, data
        text = json.dumps(data, ensure_ascii=False).lower()
        assert "ebook" in text and "eaudio" in text, data


def test_watch_ohne_neue_verfuegbarkeit_ist_exit_null(workdir):
    with FakeServer(_detail_spec(fixture("detail_gesang.json")), REPO) as server:
        setup = setup_verbund(workdir, server)
        assert setup.returncode == 0, setup.combined
        added = run_cli(
            workdir,
            server,
            ["watch", "add", KNOWN_PRODUCT, "--json"],
        )
        assert added.returncode == 0, added.combined

        watched = run_cli(workdir, server, ["watch", "--json"])
        assert watched.returncode == 0, watched.combined
        data = parse_json_stdout(watched)
        assert not data.get("fehler"), data
        assert data.get("neu_verfuegbar") == [], data
        assert "keine neuen" in json.dumps(data, ensure_ascii=False).lower()


def test_watch_meldet_bei_quellhinweis_nicht_keine_neuen(workdir):
    with FakeServer(_detail_spec(fixture("detail_gesang.json")), REPO) as server:
        setup = setup_verbund(workdir, server)
        assert setup.returncode == 0, setup.combined
        added = run_cli(
            workdir,
            server,
            ["watch", "add", KNOWN_PRODUCT, "--json"],
        )
        assert added.returncode == 0, added.combined

    with FakeServer(_detail_spec(fixture("suche_quelle_hinweis.json")), REPO) as server:
        watched = run_cli(workdir, server, ["watch", "--json"])
        assert watched.returncode != 0, watched.combined
        assert "keine neuen" not in watched.combined.lower(), watched.combined
        data = parse_json_stdout(watched)
        assert data.get("fehler"), data
