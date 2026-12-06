"""Filter vor Limit: `--verfuegbar` wird clientseitig erzwungen, Seite 2 wird
nachgeladen, wenn Seite 1 weniger als `--limit` passende Treffer hat.

Die beiden Antworten sind echte Live-Mitschnitte derselben Suche: Seite 1
(`from=0`, `size=3`, 0 verfügbare Treffer) und Seite 2 (`from=3`, `size=3`,
1 verfügbarer Treffer). Ohne Filter liefert `--limit 5` über beide Seiten
5 eindeutige Treffer.
"""

from __future__ import annotations

import json

from conftest import (
    REPO,
    base_routes,
    make_spec,
    parse_json_stdout,
    run_cli,
    search_pages_formsteps,
    setup_verbund,
)

from fake_server import FakeServer


def _server():
    spec = make_spec(base_routes(), search_pages_formsteps())
    return FakeServer(spec, REPO)


def _search_requests(server: FakeServer):
    return [request for request in server.requests if request.path.endswith("/search")]


def _post_filter_fields(server: FakeServer):
    fields = []
    for request in _search_requests(server):
        body = json.loads(request.raw_body.decode("utf-8"))
        for entry in body.get("postFilters") or []:
            fields.append(entry.get("field"))
    return fields


def test_verfuegbar_limit_laedt_seite2_nach(workdir):
    with _server() as server:
        setup = setup_verbund(workdir, server)
        assert setup.returncode == 0, setup.combined

        result = run_cli(
            workdir,
            server,
            [
                "suche",
                "Gesang der Flusskrebse",
                "--verfuegbar",
                "--limit",
                "1",
                "--json",
            ],
        )
        assert result.returncode == 0, result.combined
        data = parse_json_stdout(result)

        assert data["anzahl"] == 1, data
        treffer = data["treffer"]
        assert len(treffer) == 1, data
        assert all(item["verfuegbar"] is True for item in treffer), data
        assert treffer[0]["titel"] == "Moorlande", data
        assert len(_search_requests(server)) >= 2, "Seite 2 wurde nicht nachgeladen"


def test_limit_groesser_als_seitengroesse_liefert_eindeutige_treffer(workdir):
    with _server() as server:
        setup = setup_verbund(workdir, server)
        assert setup.returncode == 0, setup.combined

        result = run_cli(
            workdir,
            server,
            [
                "suche",
                "Gesang der Flusskrebse",
                "--limit",
                "5",
                "--json",
            ],
        )
        assert result.returncode == 0, result.combined
        data = parse_json_stdout(result)

        assert data["anzahl"] == 5, data
        treffer = data["treffer"]
        assert len(treffer) == 5, data
        ids = [item["id"] for item in treffer]
        assert len(ids) == len(set(ids)), f"Doppelte Treffer über Seiten: {ids}"
        assert len(_search_requests(server)) >= 2, "Seite 2 wurde nicht nachgeladen"


def test_autor_teiltreffer_wird_clientseitig_gefiltert(workdir):
    with _server() as server:
        setup = setup_verbund(workdir, server)
        assert setup.returncode == 0, setup.combined

        result = run_cli(
            workdir,
            server,
            [
                "suche",
                "Gesang der Flusskrebse",
                "--typ",
                "ebook",
                "--autor",
                "DELIA OWENS",
                "--limit",
                "1",
                "--json",
            ],
        )
        assert result.returncode == 0, result.combined
        data = parse_json_stdout(result)

        assert data["anzahl"] == 1, data
        assert data["treffer"][0]["autor"] == "Delia Owens", data
        fields = _post_filter_fields(server)
        assert "authors_fullName" not in fields, fields
