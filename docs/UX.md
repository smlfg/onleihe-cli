# UX-Spec: onleihe

Diese UX-Spec beschreibt die Onleihe 3.0 als Terminal-Werkzeug `onleihe`. Alle Befehle sind so abtippbar, wie ein Mensch sie eingibt. Die Live-Erkundung fand am 06.12.2026 statt; echte Antworten liegen gekürzt und anonymisiert unter `tests/fixtures/ux/`. Datumsfelder sind auf Tagesgrenzen normalisiert, damit die Wartezeit unabhängig von der Uhrzeit 40 Tage ergibt.

## Meta

`ONLEIHE_HEUTE` ist nur für deterministische Tests gesetzt (Wartezeiten und Datumsausgaben). `ONLEIHE_API_BASE_URL` ersetzt `https://api.onleihe.de` durch einen Fake-Server. Die Zugangsdaten kommen im Betrieb aus `onleihe login`; die Env-Variablen sind nur für Agenten.

```ux-meta
{"tool": "onleihe",
 "install": "pipx install git+https://github.com/smlfg/onleihe-cli",
 "base_url_env": "ONLEIHE_API_BASE_URL",
 "env": {"ONLEIHE_HEUTE": "2026-12-06"},
 "credential_env": ["ONLEIHE_USER", "ONLEIHE_PASSWORD"]}
```

## Sitzungen

### Installation und Login

Der Login fragt Verbund oder Stadt, Bibliothek, Ausweisnummer und Passwort interaktiv. Das Passwort wird verdeckt eingegeben und nicht gespeichert. Tokens und Zugang landen in `~/.config/onleihe-cli/config` (Ordner 0700, Datei 0600). Als Login-Beweis wird nach dem Login das Konto geladen. Die Antworten `login_synthetisch.json`, `my_media_synthetisch.json` und die Kontozeile sind synthetisch, weil für dieses Tool kein echtes Bibliothekskonto freigegeben wurde; sie sind an ihren Dateinamen erkennbar.

```ux-session
$ pipx install git+https://github.com/smlfg/onleihe-cli
$ onleihe login
< Verbund oder Stadt (z. B. Heilbronn):
> Heilbronn
< Bibliothek (Name oder Nummer):
> Stadtbibliothek Heilbronn
< Ausweisnummer:
> testausweis
< Passwort:
> geheim
< Login erfolgreich: testausweis (Stadtbibliothek Heilbronn)
$ onleihe konto
< Konto: testausweis – Stadtbibliothek Heilbronn
< Ausgeliehen (1/15):
<   1) Der Gesang der Flusskrebse – Rückgabe 20.12.2026
< Vorgemerkt (1/10):
<   1) Moorlande – Position 2
< Merkzettel (2):
<   1) Das Porzellanzimmer
<   2) Wie Risse in der Erde
! exit 0
```

### Verbund wählen, nach Namen suchen und Medium anzeigen

Der Verbund oder die Stadt wird per Namensteil gewählt, die Bibliothek per Name. Der Suchbegriff ist positional, der Medientyp ein Filter. Die Nummern der Treffer gelten für `onleihe zeige` und `onleihe vormerken`. Die Trefferliste stammt aus einer echten Suche mit Gast-Token gegen die Onleihe-API (8 eBook-Treffer, erster Treffer nicht verfügbar).

```ux-session
$ onleihe verbund Heilbronn
< Standard: Stadtbibliothek Heilbronn
$ onleihe suche "Gesang der Flusskrebse" --typ ebook
< 1) Der Gesang der Flusskrebse – Delia Owens (eBook, 2019) – nicht verfügbar, Wartezeit ca. 40 Tage
< 2) Wie Risse in der Erde – Clare Leslie Hall (eBook, 2026) – nicht verfügbar
$ onleihe zeige 1
< Titel: Der Gesang der Flusskrebse
< Autor: Delia Owens
< Verlag: Carl Hanser Verlag GmbH & Co. KG
< Jahr: 2019
< Medientyp: eBook
< Verfügbarkeit: nicht verfügbar, Wartezeit ca. 40 Tage
! exit 0
```

### Medium verbindlich vormerken

Die schreibende Aktion braucht ein angemeldetes Konto. Die Sitzung meldet sich daher zuerst synthetisch an; danach sucht sie und zeigt vor der Bestätigung Titel, Autor und Medientyp. Die Rückfrage hat Default Nein. Bei `N` endet der Befehl, ohne den Schritt ohne `before_confirm` zu senden. Erst nach `j` wird die Vormerkung gesendet. Alle Formularschritte sind synthetisch, weil die Vormerkung live nie ausgeführt wird; der echte Request-Pfad und der Body stammen aus dem Onleihe-3.0-Bundle.

```ux-session
$ onleihe login
< Verbund oder Stadt (z. B. Heilbronn):
> Heilbronn
< Bibliothek (Name oder Nummer):
> Stadtbibliothek Heilbronn
< Ausweisnummer:
> testausweis
< Passwort:
> geheim
< Login erfolgreich: testausweis (Stadtbibliothek Heilbronn)
$ onleihe suche "Gesang der Flusskrebse" --typ ebook
< 1) Der Gesang der Flusskrebse – Delia Owens (eBook, 2019) – nicht verfügbar, Wartezeit ca. 40 Tage
$ onleihe vormerken 1
< 1) Der Gesang der Flusskrebse – Delia Owens (eBook)
< Vormerkung verbindlich? [j/N]
> j
< Vormerkung bestätigt: Der Gesang der Flusskrebse (Position 4)
! exit 0
```

## Lesende Routen

Die IDs sind aus der Live-Erkundung: Verbund `heilbronnfranken` → Onleihe-ID `6964fc789d468a92eb935aa1`, Bibliothek `Stadtbibliothek Heilbronn` → `6964fc789d468a92eb935aa2`, erster Treffer → Produkt `67092f9be0c0253d151151e7`.

Der Login ist ein POST, löst aber keine Ausleihe oder Vormerkung aus und gehört deshalb zu den lesenden Routen. Die Login-Antwort ist synthetisch und als solche benannt. Die Route für die nicht gefundene Produkt-ID dokumentiert den Fehlerfall (HTTP 404, Exit 1 mit nächstem Schritt).

```ux-routes
[{"method":"GET","path":"/management/v1/auth/domains","query_contains":"host=heilbronnfranken.onleihe.de","response":"tests/fixtures/ux/domains_heilbronnfranken.json","status":200,"content_type":"application/json; charset=utf-8"},
 {"method":"GET","path":"/user-application/v2/auth/libraries","query_contains":"onleiheIds=6964fc789d468a92eb935aa1","response":"tests/fixtures/ux/bibliotheken_heilbronnfranken.json","status":200,"content_type":"application/json; charset=utf-8"},
 {"method":"GET","path":"/user-application/v2/auth/libraries","query_contains":"page=1","response":"tests/fixtures/ux/libraries_seite1.json","status":200,"content_type":"application/json; charset=utf-8"},
 {"method":"GET","path":"/user-application/v2/auth/libraries","query_contains":"page=2","response":"tests/fixtures/ux/libraries_seite2.json","status":200,"content_type":"application/json; charset=utf-8"},
 {"method":"GET","path":"/user-application/v1/auth/libraries/6964fc789d468a92eb935aa2/login-method","response":"tests/fixtures/ux/login_methode_upa.json","status":200,"content_type":"application/json; charset=utf-8"},
 {"method":"POST","path":"/user-application/v1/auth/login","response":"tests/fixtures/ux/login_synthetisch.json","status":200,"content_type":"application/json; charset=utf-8"},
 {"method":"GET","path":"/ui/v2/pages/library/6964fc789d468a92eb935aa2/my-account","response":"tests/fixtures/ux/my_account.json","status":200,"content_type":"application/json; charset=utf-8"},
 {"method":"GET","path":"/ui/v2/pages/my-media","response":"tests/fixtures/ux/my_media_synthetisch.json","status":200,"content_type":"application/json; charset=utf-8"},
 {"method":"POST","path":"/ui/v1/onleihe/6964fc789d468a92eb935aa1/search","query_contains":"libraryId=6964fc789d468a92eb935aa2","response":"tests/fixtures/ux/suche_gesang_ebook.json","status":200,"content_type":"application/json; charset=utf-8"},
 {"method":"GET","path":"/ui/v2/pages/product-details/67092f9be0c0253d151151e7","response":"tests/fixtures/ux/detail_gesang.json","status":200,"content_type":"application/json; charset=utf-8"},
 {"method":"GET","path":"/ui/v2/pages/product-details/000000000000000000000000","response":"tests/fixtures/ux/detail_nicht_gefunden.json","status":404,"content_type":"application/json; charset=utf-8"}]
```

## Formularschritte der schreibenden Aktion

Die Vormerkung ist ein einziger POST nach der Bestätigung. Der Pfad und der Body (`automaticAcceptance`) sind aus dem Bundle abgeleitet; ausgeführt wird er live nie, deshalb `"live": "synthetisch"`. Die Antwort `vormerken_synthetisch.json` ist ebenfalls synthetisch.

```ux-formsteps
[{"id":"vormerkung","method":"POST","path":"/ui/v2/onleihe/6964fc789d468a92eb935aa1/library/6964fc789d468a92eb935aa2/user/000000000000000000000001/profiles/000000000000000000000002/products/67092f9be0c0253d151151e7/reservations","sends":["automaticAcceptance"],"response":"tests/fixtures/ux/vormerken_synthetisch.json","final":true,"live":"synthetisch"}]
```

## Befunde der Live-Erkundung

- `GET https://api.onleihe.de/management/v1/auth/domains?host=heilbronnfranken.onleihe.de` liefert den Verbund mit Onleihe-ID `6964fc789d468a92eb935aa1`.
- `GET https://api.onleihe.de/user-application/v2/auth/libraries?onleiheIds=…&page=1&size=100` liefert alle 45 Bibliotheken des Verbunds; die Suche nach `Heilbronn` findet `Stadtbibliothek Heilbronn`.
- Ohne `onleiheIds` liefert `GET https://api.onleihe.de/user-application/v2/auth/libraries?page=N&size=100` alle Bibliotheken seitenweise (`totalPages`, live 25 Seiten mit 2493 Einträgen). Wenn der Host-Lookup 404 oder leer ist, sucht die CLI dort per Teiltreffer in Name, Ort und Postleitzahl und cached die Liste 24 Stunden in `~/.cache/onleihe-cli/libraries.json`.
- Gast-Token: `POST /user-application/v1/auth/login` mit `onleiheId` und `libraryId` (ohne Benutzername/Passwort) liefert ein Token für den Katalog.
- Suche: `POST /ui/v1/onleihe/<onleiheId>/search?libraryId=<libraryId>` mit `query`, `from`, `size`, `userLanguage` und optional `postFilters` (z. B. `mediaType` = `E_BOOK`) sowie `sort`. Nur `searchTerm` im Body wird ignoriert und liefert 0 Treffer; das echte Body-Schema steht im Bundle.
- „Gesang der Flusskrebse“ ergibt 10 Treffer (8 davon eBooks mit Filter). Seite 2 wurde live mit `from=3` und `size=3` mitgeschnitten (`suche_gesang_seite2.json`); eine erfundene Folgeseite gibt es nicht.
- Detail: `GET /ui/v2/pages/product-details/<productId>?onleiheId=…&libraryId=…` liefert Beschreibung, Verlag, Jahr, Verfügbarkeit und Wartezeit. Eine unbekannte ID liefert HTTP 404 `product-not-found`.
- Eine Suche ohne Treffer liefert `totalItems: 0` (`suche_leer.json`); eine Bibliothek ohne Zugriff auf den Katalog liefert HTTP 401 `forbidden` mit Message `You don’t have permission to access the resource library`.
- Vormerkung nur aus dem Bundle abgeleitet: `POST /ui/v2/onleihe/<onleiheId>/library/<libraryId>/user/<userId>/profiles/<profileId>/products/<productId>/reservations` mit `{"automaticAcceptance": true}`. Die Nutzer- und Profil-IDs stehen in den Claims `uid` und `pid` des Login-Tokens. Live wurde nichts vorgemerkt oder ausgeliehen.
