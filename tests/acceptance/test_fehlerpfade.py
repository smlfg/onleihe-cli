"""(Nicht gefunden)-Pfade für den Detailabruf `onleihe zeige`.

Der echte Dienst liefert für eine unbekannte Produkt-ID live HTTP 404 mit
`messageId: product-not-found`. Die weiteren Formen 410, 302-Redirect und
200 mit text/html statt JSON sind aus den Learnings abgeleitet und werden hier
gegen den Fake-Server geprüft. Alle müssen Exit 1 mit "nicht gefunden" und
einem nächsten Schritt liefern, nie Exit 0 und nie einen Traceback.
"""

from __future__ import annotations

import pytest

from conftest import (
    REPO,
    UNKNOWN_PRODUCT,
    base_routes,
    fixture,
    make_spec,
    route,
    run_cli,
    setup_verbund,
    strip_ansi,
)

from fake_server import FakeServer

CASES = [
    pytest.param(
        404,
        "application/json; charset=utf-8",
        fixture("detail_nicht_gefunden.json"),
        id="404-json",
    ),
    pytest.param(
        410,
        "application/json; charset=utf-8",
        fixture("detail_nicht_gefunden.json"),
        id="410-gone",
    ),
    pytest.param(
        302,
        "text/html; charset=utf-8",
        fixture("detail_als_html.html"),
        id="302-redirect-zur-suche",
    ),
    pytest.param(
        200,
        "text/html; charset=utf-8",
        fixture("detail_als_html.html"),
        id="200-text-html-statt-json",
    ),
]


def _detail_spec(status: int, content_type: str, response: str):
    routes = base_routes()
    routes.append(
        route(
            "GET",
            f"/ui/v2/pages/product-details/{UNKNOWN_PRODUCT}",
            response,
            status=status,
            content_type=content_type,
        )
    )
    return make_spec(routes)


@pytest.mark.parametrize("status,content_type,response", CASES)
def test_zeige_unbekannte_id_ist_nicht_gefunden(
    workdir, status, content_type, response
):
    with FakeServer(_detail_spec(status, content_type, response), REPO) as server:
        setup = setup_verbund(workdir, server)
        assert setup.returncode == 0, setup.combined

        result = run_cli(
            workdir, server, ["zeige", UNKNOWN_PRODUCT], tty=True
        )
        text = strip_ansi(result.combined)
        lowered = text.lower()

        assert result.returncode == 1, f"Status {status}: {text}"
        assert "nicht gefunden" in lowered, f"Status {status}: {text}"
        assert "onleihe" in lowered, f"Status {status}: {text}"
        assert "suche" in lowered or "verbund" in lowered, f"Status {status}: {text}"
        assert "traceback (most recent call last)" not in lowered, text
        assert status in {200, 302, 404, 410}
