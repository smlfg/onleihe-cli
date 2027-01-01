"""Akzeptanztests für die UX-Sitzungen und den Merkzettel."""

from __future__ import annotations

import json

from conftest import (
    KNOWN_PRODUCT,
    LID,
    OID,
    PID,
    REPO,
    UID,
    document_spec,
    parse_json_stdout,
    route,
    run_cli,
    run_pty_steps,
    setup_login,
)

from fake_server import FakeServer


def test_login_uebernimmt_gespeicherten_verbund_bibliothek_und_ausweis(workdir):
    with FakeServer(document_spec(), REPO) as server:
        login = setup_login(workdir, server)
        assert login.returncode == 0, login.combined

        login = run_pty_steps(
            workdir, server, ["login"],
            [
                ("[heilbronnfranken.onleihe.de]", ""),
                ("[Stadtbibliothek Heilbronn]", ""),
                ("Enter für gespeicherte Nummer", ""),
                ("Passwort", "geheim"),
            ],
        )
        assert login.returncode == 0, login.combined
        assert "Login erfolgreich" in login.combined
        request = [item for item in server.requests if item.path.endswith("/auth/login")][-1]
        body = json.loads(request.raw_body)
        assert (body["onleiheId"], body["libraryId"], body["username"]) == (OID, LID, "testausweis")


def test_sitzung_installation_login_und_konto(workdir):
    with FakeServer(document_spec(), REPO) as server:
        login = run_pty_steps(
            workdir,
            server,
            ["login"],
            [
                ("Verbund", "heilbronnfranken"),
                ("Bibliothek", "Stadtbibliothek Heilbronn"),
                ("Ausweisnummer", "testausweis"),
                ("Passwort", "geheim"),
            ],
        )
        assert login.returncode == 0, login.combined
        assert "Login erfolgreich: testausweis" in login.combined

        konto = run_cli(workdir, server, ["konto"], tty=True)
        assert konto.returncode == 0, konto.combined
        assert [
            request.values.get("profileId")
            for request in server.requests
            if request.method == "GET" and request.path == "/ui/v2/pages/my-media"
        ] == [[PID]]
        assert "Konto: testausweis" in konto.combined
        assert "Ausgeliehen (1/15):" in konto.combined
        assert "Der Gesang der Flusskrebse" in konto.combined
        assert "Rückgabe 20.12.2026" in konto.combined
        assert "Vorgemerkt (1/10):" in konto.combined
        assert "Moorlande" in konto.combined
        assert "Position 2" in konto.combined
        assert "Merkzettel (2):" in konto.combined
        assert "Das Porzellanzimmer" in konto.combined
        assert "Wie Risse in der Erde" in konto.combined
        assert "Traceback (most recent call last)" not in konto.combined


def test_sitzung_verbund_suche_und_zeige(workdir):
    with FakeServer(document_spec(), REPO) as server:
        verbund = run_pty_steps(
            workdir,
            server,
            ["verbund", "heilbronnfranken"],
            [("Bibliothek", "Stadtbibliothek Heilbronn")],
        )
        assert verbund.returncode == 0, verbund.combined
        assert "Standard: Stadtbibliothek Heilbronn" in verbund.combined
        assert "Verbund Heilbronn" in verbund.combined

        suche = run_cli(
            workdir,
            server,
            ["suche", "Gesang der Flusskrebse", "--typ", "ebook"],
            tty=True,
        )
        assert suche.returncode == 0, suche.combined
        assert "1) Der Gesang der Flusskrebse" in suche.combined
        assert "Delia Owens" in suche.combined
        assert "eBook" in suche.combined
        assert "nicht verfügbar, Wartezeit ca. 40 Tage" in suche.combined
        assert "2) Wie Risse in der Erde" in suche.combined

        zeige = run_cli(workdir, server, ["zeige", "1"], tty=True)
        assert zeige.returncode == 0, zeige.combined
        assert "Titel: Der Gesang der Flusskrebse" in zeige.combined
        assert "Autor: Delia Owens" in zeige.combined
        assert "Verlag: Carl Hanser Verlag GmbH & Co. KG" in zeige.combined
        assert "Jahr: 2019" in zeige.combined
        assert "Medientyp: eBook" in zeige.combined
        assert "Verfügbarkeit: nicht verfügbar, Wartezeit ca. 40 Tage" in zeige.combined
        assert "Traceback (most recent call last)" not in zeige.combined


def test_sitzung_medium_vormerken(workdir):
    with FakeServer(document_spec(), REPO) as server:
        login = run_pty_steps(
            workdir,
            server,
            ["login"],
            [
                ("Verbund", "heilbronnfranken"),
                ("Bibliothek", "Stadtbibliothek Heilbronn"),
                ("Ausweisnummer", "testausweis"),
                ("Passwort", "geheim"),
            ],
        )
        assert login.returncode == 0, login.combined

        suche = run_cli(
            workdir,
            server,
            ["suche", "Gesang der Flusskrebse", "--typ", "ebook"],
            tty=True,
        )
        assert suche.returncode == 0, suche.combined
        assert "1) Der Gesang der Flusskrebse" in suche.combined

        vormerken = run_pty_steps(
            workdir,
            server,
            ["vormerken", "1"],
            [("[j/N]", "j")],
        )
        assert vormerken.returncode == 0, vormerken.combined
        assert "1) Der Gesang der Flusskrebse" in vormerken.combined
        assert "Delia Owens" in vormerken.combined
        assert "(eBook)" in vormerken.combined
        assert "Vormerkung bestätigt: Der Gesang der Flusskrebse" in vormerken.combined
        assert "Position 4" in vormerken.combined
        assert "Traceback (most recent call last)" not in vormerken.combined

        sent = [step_id for step_id, _ in server.sent_formsteps()]
        assert "vormerkung" in sent, f"Formsteps gesendet: {sent}"


def test_merke_add_setzt_medium_nach_bestaetigung_auf_merkzettel(workdir):
    path = f"/user-application/v1/users/{UID}/wishlists/default/items"
    spec = document_spec()
    spec.routes.append(route("POST", path, status=204))
    command = ["merke", "add", KNOWN_PRODUCT]
    with FakeServer(spec, REPO) as server:
        assert run_cli(workdir, server, command).returncode == 4
        assert not server.requests
        login = setup_login(workdir, server)
        assert login.returncode == 0, login.combined

        preview = run_cli(workdir, server, command)
        assert preview.returncode == 2, preview.combined
        assert parse_json_stdout(preview)["vorschau"]["id"] == KNOWN_PRODUCT
        cancelled = run_pty_steps(
            workdir, server, command, [("Auf den Merkzettel setzen? [j/N]", "n")]
        )
        assert cancelled.returncode == 0, cancelled.combined
        assert all(
            request.path == "/user-application/v1/auth/login"
            for request in server.requests
            if request.method == "POST"
        )

        search = run_cli(workdir, server, ["suche", "Gesang der Flusskrebse", "--typ", "ebook"])
        assert search.returncode == 0, search.combined
        before_write = len(server.requests)
        result = run_cli(workdir, server, ["merke", "add", "1", "--confirm"])
        assert result.returncode == 0, result.combined
        assert parse_json_stdout(result)["aktion"] == "merke add"
        writes = [
            request for request in server.requests[before_write:]
            if request.method == "POST"
            and request.path != "/user-application/v1/auth/login"
        ]
        assert [request.path for request in writes] == [path]
        assert json.loads(writes[0].raw_body) == {
            "profileId": PID,
            "productId": KNOWN_PRODUCT,
            "isPinned": False,
        }


def test_merke_remove_entfernt_eintrag_aus_merke_list(workdir):
    product_id = "695851a7cb34c9d0aa3c0399"
    path = f"/user-application/v1/users/{UID}/wishlists/default/items/{product_id}"
    spec = document_spec()
    spec.routes.append(route("DELETE", path, status=204))
    with FakeServer(spec, REPO) as server:
        assert run_cli(workdir, server, ["merke", "list"]).returncode == 4
        login = setup_login(workdir, server)
        assert login.returncode == 0, login.combined

        listed = run_cli(workdir, server, ["merke", "list"], tty=True)
        assert listed.returncode == 0, listed.combined
        assert "2) Wie Risse in der Erde" in listed.combined
        as_json = run_cli(workdir, server, ["merke", "list", "--json"])
        assert as_json.returncode == 0, as_json.combined
        assert parse_json_stdout(as_json)["merkzettel"][1]["id"] == product_id

        command = ["merke", "remove"]
        missing = run_cli(workdir, server, [*command, KNOWN_PRODUCT, "--confirm"])
        assert missing.returncode == 1, missing.combined
        preview = run_cli(workdir, server, [*command, product_id])
        assert preview.returncode == 2, preview.combined
        assert parse_json_stdout(preview)["vorschau"]["id"] == product_id
        question = "Vom Merkzettel entfernen? [j/N]"
        cancelled = run_pty_steps(workdir, server, [*command, "2"], [(question, "n")])
        assert cancelled.returncode == 0, cancelled.combined
        assert not any(request.method == "DELETE" for request in server.requests)

        result = run_pty_steps(workdir, server, [*command, "2"], [(question, "j")])
        assert result.returncode == 0, result.combined
        assert "Vom Merkzettel entfernt: Wie Risse in der Erde" in result.combined
        deletes = [request for request in server.requests if request.method == "DELETE"]
        assert [request.path for request in deletes] == [path]
        assert deletes[0].raw_body == b""
