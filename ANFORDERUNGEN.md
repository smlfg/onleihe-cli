# Anforderungen: onleihe-cli

## Zweck

`onleihe` bringt die Onleihe 3.0 in das Terminal. Menschen und Agenten sollen den
Katalog ihres Bibliotheksverbunds durchsuchen, ein Medium mit Verfügbarkeit und
Wartezeit ansehen, nach dem Login ihr Medienkonto lesen, ein Medium vormerken oder
ausleihen und eine Watch auf frei werdende Titel setzen können. Das Werkzeug ist
inoffiziell und nutzt ausschließlich die öffentliche Web-API derselben Onleihe, die
auch die React-SPA im Browser verwendet.

Der typische Agentenfall lautet: „Gibt es *Der Gesang der Flusskrebse* als eBook in
meiner Onleihe, ist es gerade frei, und merke es vor, wenn nicht.“ Dafür müssen
Suche, Detail, Konto und Vormerkung ohne Nachschlagen von IDs funktionieren.

## Nutzer-Aufgaben

1. **Installieren und anmelden.** `pipx install git+https://github.com/smlfg/onleihe-cli`,
   danach `onleihe login`. Der Login fragt Verbund, Bibliothek, Ausweisnummer und
   Passwort interaktiv; das Passwort wird verdeckt gelesen und nicht gespeichert.
2. **Verbund und Bibliothek per Name wählen.** `onleihe verbund heilbronnfranken`
   löst den Verbund auf, listet die Bibliotheken und merkt die Auswahl als Standard.
3. **Katalog durchsuchen.** `onleihe suche "Gesang der Flusskrebse" --typ ebook`
   durchsucht den Katalog mit dem Gast-Token, auch ohne Login. Filter für
   Medientyp, Verfügbarkeit, Sprache, Autor und Sortierung sowie `--limit` sind
   erlaubt.
4. **Ein Medium ansehen.** `onleihe zeige 1` zeigt Titel, Autor, Verlag, Jahr,
   Medientyp, Verfügbarkeit, Wartezeit und Beschreibung des Treffers aus der
   letzten Suche. Alternativ ist die Produkt-ID erlaubt.
5. **Medienkonto lesen.** `onleihe konto` zeigt Ausleihen mit Rückgabedatum,
   Vormerkungen mit Position und den Merkzettel. Dafür ist ein Login nötig.
6. **Vormerken oder ausleihen.** `onleihe vormerken 1` und `onleihe ausleihen 1`
   zeigen zuerst Titel, Autor und Medientyp, fragen im Terminal
   `Vormerkung verbindlich? [j/N]` bzw. `Ausleihe verbindlich? [j/N]` und senden
   erst nach `j`. Bei `N` wird kein Schritt ohne `before_confirm` gesendet.
   `--confirm` ist nur für Agenten gedacht.
7. **Watch auf Verfügbarkeit.** `onleihe watch add 1`, `onleihe watch list`,
   `onleihe watch remove 1` und `onleihe watch` melden, sobald ein beobachtetes
   Medium verfügbar wird.

## Nachfrage

Stand: 06.12.2026, Demand-Gate aus dem Tool-Brief.

- PyPI `onleihe`/`onleihe-cli`: HTTP 404, kein installierbares Paket.
- npm `onleihe`: 0 Pakete.
- GitHub `onleihe mcp`: 0 Treffer, also kein MCP-Server.
- Belegte Eigenbauten und Scraper:
  - `nzb-tuxxx/Onleiharr` (★32): Monitoring, Benachrichtigung und Ausleihe,
    Push 23.11.2026.
  - `method-marco/rm-onleihe`: reMarkable-App zum Ausleihen, 11/2026.
  - `tobias-zieger/onleihe-search`: Metasuche über Kataloge, 11/2026.
  - `vaupunkt/Onleihe-Checker` (★5): Chrome-Extension, 11/2026.
  - `philipthamm/AutomatedOnleihe`: Suchen, Ausleihen, Download.
  - `marcusfey/onleihe-monitor` (★6), `nunq/onleihe-dl` (★6).
- Lücke: kein installierbares Such- und Kontowerkzeug für das Terminal, kein
  MCP. Viele Alt-Tools zielen noch auf die alte
  `onleihe.de/<lib>/frontend`-Oberfläche, die inzwischen auf Onleihe 3.0
  weiterleitet. Diese CLI setzt direkt auf der 3.0-API auf.

## Datenquelle

- SPA und Verbundauflösung: `https://<verbund>.onleihe.de`, API unter
  `https://api.onleihe.de`.
- Verbund: `GET /management/v1/auth/domains?host=<verbund>.onleihe.de` liefert
  Onleihe-ID und Verbundname.
- Bibliotheken: `GET /user-application/v2/auth/libraries?onleiheIds=<oid>&page=1&size=100`.
- Gast-Token: `POST /user-application/v1/auth/login` mit `onleiheId` und
  `libraryId`; ohne Bibliothek liefert der Katalog HTTP 401.
- Suche: `POST /ui/v1/onleihe/<oid>/search?libraryId=<lid>` mit
  `query`, `from`, `size`, `userLanguage` und optional `postFilters`/`sort`.
- Detail: `GET /ui/v2/pages/product-details/<productId>?onleiheId=<oid>&libraryId=<lid>`.
- Konto: `GET /ui/v2/pages/library/<lid>/my-account` und
  `GET /ui/v2/pages/my-media?userId=<uid>`.
- Vormerkung/Ausleihe: POST-Pfade aus dem Onleihe-3.0-Bundle, siehe
  `docs/UX.md` und `INTERFACE.md`.

Die Live-Erkundung am 06.12.2026 hat den Gast-Token, die Verbund- und
Bibliothekslisten, die Suche (inklusive echter Seite 2) und das Detail lesend
belegt. Echte Antworten liegen gekürzt und anonymisiert unter
`tests/fixtures/ux/`; synthetische Antworten sind an `*_synthetisch.json`
erkennbar.

## Grenzen

- **Inoffiziell.** Keine Verbindung zur divibib GmbH oder zur Onleihe. Nutzung
  nur mit einem eigenen Bibliotheksausweis und im Rahmen der jeweiligen
  Bibliotheksbedingungen.
- **Live nur lesend getestet.** Suche, Detail und Gast-Konto sind live belegt.
  Ein echter Benutzername/Passwort-Login, Konto, Vormerkung und Ausleihe wurden
  live nie ausgeführt, weil kein Konto freigegeben ist. Diese Teile sind
  synthetisch und in `docs/UX.md` als `"live": "synthetisch"` markiert.
- **Keine Downloads, keine DRM-Umgehung.** `drm-facade`-Aufrufe und ePub-/PDF-
  Downloads sind ausgeschlossen.
- **Höflichkeit.** Höchstens eine Anfrage pro Sekunde, kein Massenabzug des
  Katalogs, User-Agent mit Repo-URL.
- **Datenschutz.** Kontodaten nur lokal anzeigen, nie in Fixtures oder Logs.
  Tokens in Fixtures sind Platzhalter.
- **Keine erfundenen Daten.** 0 Treffer ist nur zulässig, wenn die Quelle
  ausdrücklich `totalItems: 0` für eine gültige Anfrage mit `libraryId` meldet.
  Ein Quellhinweis im 200-Body ist ein Fehler, keine leere Trefferliste.
- **Schreibende Aktionen** senden live nie ohne ausdrückliche Bestätigung und
  sind im nicht-interaktiven Betrieb nur mit `--confirm` erlaubt.
