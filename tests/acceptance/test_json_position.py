"""`--json` vor und nach jedem Unterkommando liefert genau ein JSON-Objekt.

Mindestens ein Fall läuft in einem echten PTY, damit die globale Option auch im
TTY an beiden Stellen gilt. Argparse-Falle: in Unterparsern
`default=argparse.SUPPRESS` setzen, sonst überschreibt der Unterparser den
globalen Wert.
"""

from __future__ import annotations

import json

import pytest

from conftest import (
    KNOWN_PRODUCT,
    LID,
    OID,
    PID,
    REPO,
    UID,
    document_spec,
    json_positions,
    route,
    run_cli,
    setup_login,
    setup_verbund,
    strip_ansi,
)

from fake_server import FakeServer


def _all_spec():
    spec = document_spec()
    common = f"/ui/v2/onleihe/{OID}/library/{LID}"
    spec.routes.extend(
        [
            route(
                "POST",
                f"{common}/users/{UID}/profiles/{PID}/lends",
                "tests/fixtures/ux/vormerken_synthetisch.json",
            ),
            route(
                "POST",
                f"{common}/user/{UID}/profiles/{PID}/lends",
                "tests/fixtures/ux/vormerken_synthetisch.json",
            ),
            route(
                "POST",
                f"{common}/users/{UID}/profiles/{PID}/products/{KNOWN_PRODUCT}/lends",
                "tests/fixtures/ux/vormerken_synthetisch.json",
            ),
        ]
    )
    return spec


# (name, argv, vorbereitung, zusatz-env)
CASES = [
    ("verbuende", ["verbuende", "heilbronnfranken"], "none", {}),
    (
        "verbund",
        [
            "verbund",
            "heilbronnfranken",
            "--bibliothek",
            "Stadtbibliothek Heilbronn",
        ],
        "none",
        {},
    ),
    (
        "suche",
        ["suche", "Gesang der Flusskrebse", "--typ", "ebook", "--limit", "2"],
        "verbund",
        {},
    ),
    ("zeige", ["zeige", KNOWN_PRODUCT], "verbund", {}),
    ("konto", ["konto"], "login", {}),
    ("watch-add", ["watch", "add", KNOWN_PRODUCT], "verbund", {}),
    ("watch-list", ["watch", "list"], "verbund", {}),
    ("watch-remove", ["watch", "remove", KNOWN_PRODUCT], "verbund", {}),
    ("watch", ["watch"], "verbund", {}),
    (
        "vormerken",
        ["vormerken", KNOWN_PRODUCT, "--confirm"],
        "login",
        {},
    ),
    (
        "ausleihen",
        ["ausleihen", KNOWN_PRODUCT, "--confirm"],
        "login",
        {},
    ),
    (
        "login",
        [
            "login",
            "--verbund",
            "heilbronnfranken",
            "--bibliothek",
            "Stadtbibliothek Heilbronn",
        ],
        "none",
        {"ONLEIHE_USER": "testausweis", "ONLEIHE_PASSWORD": "geheim"},
    ),
    ("logout", ["logout"], "none", {}),
]


def _prepare(workdir, server, preparation: str) -> None:
    if preparation == "verbund":
        result = setup_verbund(workdir, server)
        assert result.returncode == 0, result.combined
    elif preparation == "login":
        result = setup_login(workdir, server)
        assert result.returncode == 0, result.combined


@pytest.mark.parametrize("name,argv,preparation,extra_env", CASES, ids=[row[0] for row in CASES])
def test_json_vor_und_nach_dem_unterkommando(
    workdir, name, argv, preparation, extra_env
):
    with FakeServer(_all_spec(), REPO) as server:
        _prepare(workdir, server, preparation)
        for variant in json_positions(argv):
            result = run_cli(workdir, server, variant, extra_env=extra_env)
            assert result.returncode == 0, (
                f"{name} {variant}: Exit {result.returncode}\n{result.combined}"
            )
            text = result.stdout.strip()
            assert text, f"{name} {variant}: kein JSON auf stdout"
            data = json.loads(text)
            assert isinstance(data, dict), f"{name} {variant}: {data!r}"
            assert data, f"{name} {variant}: leeres JSON-Objekt"
            assert "Traceback (most recent call last)" not in result.combined


def test_json_beide_stellungen_im_tty(workdir):
    with FakeServer(_all_spec(), REPO) as server:
        setup = setup_verbund(workdir, server)
        assert setup.returncode == 0, setup.combined

        argv = ["suche", "Gesang der Flusskrebse", "--typ", "ebook", "--limit", "2"]
        for variant in json_positions(argv):
            result = run_cli(workdir, server, variant, tty=True)
            assert result.returncode == 0, result.combined
            text = strip_ansi(result.combined).strip()
            data = json.loads(text)
            assert isinstance(data, dict), data
            assert data["anzahl"] >= 1, data
