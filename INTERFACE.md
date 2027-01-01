# Interface: onleihe

Befehl: `onleihe`. Python-Paket: `onleihe` (unter `src/`). Console-Script: `onleihe`.
Alle Befehle sind auch als `python -m onleihe …` erreichbar.

## Aufruf

```text
onleihe [--json] <kommando> [argumente] [optionen]
```

`--json` ist eine globale Option und darf **vor oder nach** dem Unterkommando
stehen; beide Stellungen liefern dasselbe JSON-Objekt auf stdout. In Unterparsern
wird sie mit `default=argparse.SUPPRESS` definiert, damit der globale Wert nicht
überschrieben wird. Im TTY kommt ohne `--json` lesbarer Text; mit `--json` oder
wenn stdout kein TTY ist, kommt genau ein JSON-Objekt.

Globale Optionen:

| Option | Bedeutung |
|---|---|
| `--json` | JSON auf stdout (Prompts und Hinweise auf stderr) |
| `--version` | Version ausgeben, Exit 0 |
| `--help`, `-h` | Hilfe ausgeben, Exit 0 |

## Unterkommandos

### `onleihe verbuende [NAME]`

Listet Verbünde und Bibliotheken. `NAME` ist ein Namensteil des Verbunds oder ein
Host wie `heilbronnfranken` bzw. `heilbronnfranken.onleihe.de`. Ohne `NAME` wird
der gespeicherte Standard verwendet; ohne Standard ist das ein Usage-Fehler.

- Argument: `NAME` (optional), positionaler Namensteil.
- Ausgabe: Verbundname, Onleihe-ID und Bibliotheken mit Name, Ort und ID.
- Kein Login nötig.

### `onleihe verbund NAME [--bibliothek NAME|NR]`

Wählt den Standard-Verbund und die Standard-Bibliothek. `NAME` ist ein
Namensteil des Verbunds (z. B. `heilbronnfranken`). Die Bibliothek wird per
`--bibliothek` gewählt oder im TTY aus einer nummerierten Liste interaktiv
abgefragt. Ohne TTY und ohne `--bibliothek` wird die Liste ausgegeben und mit
Exit 2 beendet.

- Argument: `NAME` (Pflicht), positionaler Verbund-Namensteil.
- Option: `--bibliothek NAME|NR` (optional, für Agenten und Tests).
- Ausgabe im TTY: `Standard: Stadtbibliothek Heilbronn – Verbund Heilbronn`.
- Kein Login nötig.

### `onleihe suche BEGRIFF [optionen]`

Durchsucht den Katalog des Standard-Verbunds. `BEGRIFF` ist positional.
Ohne Login wird ein Gast-Token für die gewählte Bibliothek geholt.

| Option | Werte | Bedeutung |
|---|---|---|
| `--typ` | `ebook`, `eaudio`, `epaper`, `evideo` | Medientyp-Filter |
| `--verfuegbar` | Flag | nur aktuell verfügbare Treffer; clientseitig erzwungen |
| `--sprache` | z. B. `de`, `en`, `fr` | Sprachfilter; als PostFilter an die Quelle |
| `--autor` | `NAME` | Autor-Filter; clientseitig als Teiltreffer ohne Groß-/Kleinschreibung |
| `--sortierung` | `neu`, `titel`, `relevanz` | Sortierung (Default `relevanz`) |
| `--limit` | `1..100`, Default `20` | maximale Trefferzahl |

- Filter werden **vor** dem Limit angewendet. Reichen die passenden Treffer
  einer Seite nicht, werden Folgeseiten nachgeladen, bis `--limit` erreicht ist
  oder die Quelle endet. Ohne Filter werden bei `--limit N` genau `N`
  eindeutige Treffer geliefert, sofern die Quelle genug hat (auch über
  Seitengrenzen).
- Seitengröße der ersten Anfrage: `min(100, max(--limit, 20))`. Für Folgeseiten
  gilt `from = (seite - 1) * size` mit der von der Quelle gemeldeten `size`.
- `--typ pdf` oder ein unbekannter Sprachcode ist ein Usage-Fehler mit Exit 2
  und den erlaubten Werten.
- Ohne gewählten Verbund/Bibliothek: Exit 2 mit
  `onleihe verbund NAME`.
- Echte leere Trefferliste (`totalItems: 0`): Exit 0, Text `Keine Treffer.`,
  JSON `"anzahl": 0`.
- Antwort ohne Suchdaten, aber mit `message`/`messageId` oder HTML-Hinweis
  (z. B. „zu viele Treffer“, „Suche einschränken“, Eingabefehler): Exit 3 mit
  der Quellmeldung und einem nächsten Schritt; niemals `"anzahl": 0`.
- HTTP 401: einmal neuen Gast-Token holen; bleibt es bei 401, Exit 3 mit
  Hinweis auf `onleihe verbund NAME`.

### `onleihe zeige NR|ID`

Zeigt ein Medium. `NR` ist die Nummer aus der letzten Suche, `ID` eine
24-stellige Produkt-ID. Im TTY werden Titel, Autor, Verlag, Jahr, Medientyp,
Verfügbarkeit/Wartezeit und Beschreibung ausgegeben.

- Argument: `NR|ID` (Pflicht).
- Nicht gefunden (HTTP 404/410, 3xx-Redirect, 200 mit HTML statt JSON): Exit 1,
  Text enthält `nicht gefunden` und einen nächsten Schritt wie
  `onleihe suche "TITEL"`.
- Unbekannte Nummer ohne vorherige Suche: Exit 1 mit Hinweis auf `onleihe suche`.

### `onleihe konto`

Liest das Medienkonto: Ausleihen mit Rückgabedatum, Vormerkungen mit Position
und den Merkzettel.

- Braucht einen gespeicherten Login. Ohne Login: Exit 4,
  `Login fehlt – onleihe login`.
- Ausgabe im TTY u. a. `Konto: <ausweis> – <bibliothek>`,
  `Ausgeliehen (n/max):`, `Vorgemerkt (n/max):`, `Merkzettel (n):`.
- Datum als `TT.MM.JJJJ`.

### `onleihe merke add NR|ID|TITEL [--confirm]`

Setzt ein Medium auf den Onleihe-Merkzettel, den `onleihe konto` anzeigt.
Erfordert einen Login und nutzt dieselbe Titelauswahl wie `vormerken`.
Im Terminal bestätigt `j` die Frage `Auf den Merkzettel setzen? [j/N]`.
Ohne TTY erfordert die Aktion `--confirm`. Fehlt die Bestätigung, zeigt die
CLI eine Vorschau und beendet sich mit Exit 2.

### `onleihe merke list`

Listet die Einträge des Onleihe-Merkzettels nummeriert. Erfordert einen Login.
Die JSON-Ausgabe enthält die Einträge unter `merkzettel`.

### `onleihe merke remove NR|ID|TITEL [--confirm]`

Entfernt einen Eintrag vom Onleihe-Merkzettel. `NR` ist die Nummer in
`onleihe merke list`. Alternativ sind Produkt-ID und vollständiger Titel
eines Merkzettel-Eintrags erlaubt. Login, Vorschau und Bestätigung funktionieren
wie bei `merke add`.

### `onleihe vormerken NR|TITEL [--confirm]`

Merkt ein Medium verbindlich vor. Ohne TTY und ohne `--confirm` wird nur eine
Vorschau ausgegeben (Exit 2). Im TTY erscheint die Zusammenfassung und
`Vormerkung verbindlich? [j/N]` mit Default Nein. `N` sendet nichts; `j` sendet
alle Formularschritte in der Reihenfolge aus `docs/UX.md`.

- Argument: `NR|ID|TITEL` (Pflicht). Bei einem Titel wird zuerst gesucht; bei
  mehreren Treffern entscheidet im TTY eine nummerierte Auswahl.
- Option: `--confirm` (nur Agenten; ersetzt die interaktive Bestätigung).
- Braucht Login: ohne Login Exit 4 mit `onleihe login`.
- API-Fehlercodes werden übersetzt: `already-reserved` → „Bereits vorgemerkt“,
  `max-number-of-reservations` → „Vormerklimit erreicht“,
  `media-type-not-reservable` → „Dieser Medientyp ist nicht vormerkbar“,
  `not-logged-in` → Exit 4.
- Erfolg: `Vormerkung bestätigt: <Titel> (Position N)`.

### `onleihe ausleihen NR|TITEL [--confirm]`

Wie `vormerken`, aber für eine Ausleihe. TTY-Frage
`Ausleihe verbindlich? [j/N]`, Erfolg `Ausleihe bestätigt: <Titel> (Rückgabe
TT.MM.JJJJ)`. Fehlercode `already-lent` → „Bereits ausgeliehen“.

### `onleihe watch add NR|ID`, `onleihe watch list`, `onleihe watch remove NR|ID`, `onleihe watch`

- `watch add NR|ID`: beobachtet ein Medium (Titel/ID aus letzter Suche oder
  direkt). Speichert lokal in `state.json`; erneutes Hinzufügen ist idempotent.
- `watch list`: listet beobachtete Medien.
- `watch remove NR|ID`: entfernt eine Beobachtung; idempotent.
- `watch`: prüft alle Beobachtungen und meldet `jetzt verfügbar: <Titel>`. Ohne
  neue Verfügbarkeit: `keine neuen`. Meldet die Quelle einen Hinweis statt
  Daten, endet `watch` mit Exit 3 und **nicht** mit `keine neuen`.

### `onleihe login [--verbund NAME] [--bibliothek NAME|NR]`

Fragt im TTY `Verbund`, `Bibliothek`, `Ausweisnummer` und `Passwort`
(verdeckt, `getpass`). Gespeicherte Vorgaben lassen sich mit Enter übernehmen.
Die Ausweisnummer wird nur für die bisherige Bibliothek vorgeschlagen.
Mit `--verbund`/`--bibliothek` und den Env-Variablen
`ONLEIHE_USER`/`ONLEIHE_PASSWORD` läuft der Login auch ohne TTY (nur Agenten).
Speichert Tokens und Zugang in der Konfigurationsdatei, nie im Repo.

- Erfolg: `Login erfolgreich: <ausweis> (<bibliothek>)`.
- Fehler: Exit 1 mit nächstem Schritt (`onleihe login` erneut, Zugangsdaten
  prüfen); keine Tracebacks, auch nicht bei Strg+C/EOF.
- Login gilt erst als erfolgreich, wenn das Konto (`my-account`/`my-media`)
  geladen werden konnte.

### `onleihe login refresh`

Erneuert das Zugriffstoken der gespeicherten Anmeldung ohne Eingaben. Ein
gültiges Refresh-Token ist erforderlich. Bei Erfolg lautet der JSON-Status
`erneuert`, bei fehlender oder abgelaufener Anmeldung lautet der Exit-Code 4.

### `onleihe logout`

Löscht Tokens und Login lokal. Idempotent, Exit 0 auch ohne Login.

## Exit-Codes

| Code | Bedeutung |
|---|---|
| `0` | Erfolg, auch echte leere Trefferliste (`totalItems: 0`) |
| `1` | Nicht gefunden oder fachlicher Fehler (404, 410, 3xx, 200 ohne Daten) |
| `2` | Usage/Config: fehlender Verbund, ungültiger Filterwert, fehlende Bestätigung |
| `3` | Netz-/Quellfehler: HTTP 5xx, 401 nach Token-Erneuerung, Quellhinweis im 200-Body, Timeout |
| `4` | Login fehlt, ist abgelaufen oder der Kontozugriff wurde verweigert |

Usage-Fehler nennen die erlaubten Werte. Jeder Fehler nennt den nächsten Schritt.
Fehler-JSON enthält `"fehler"`, `"exit"` und `"hinweis"`.

## Ausgabeformate

Text (TTY, ohne `--json`):

```text
1) Der Gesang der Flusskrebse – Delia Owens (eBook, 2019) – nicht verfügbar, Wartezeit ca. 40 Tage
```

Verfügbarkeit ist `frei` oder `nicht verfügbar, Wartezeit ca. N Tage`; Datum ist
`TT.MM.JJJJ`.

JSON (mit `--json` oder stdout kein TTY), Beispiele:

```json
{"anzahl": 1, "treffer": [{"nummer": 1, "id": "67092f9be0c0253d151151e7", "titel": "Der Gesang der Flusskrebse", "autor": "Delia Owens", "typ": "eBook", "jahr": 2019, "verfuegbar": false, "wartezeit_tage": 40}]}
```

```json
{"id": "67092f9be0c0253d151151e7", "titel": "Der Gesang der Flusskrebse", "autor": "Delia Owens", "verlag": "Carl Hanser Verlag GmbH & Co. KG", "jahr": 2019, "typ": "eBook", "verfuegbar": false, "wartezeit_tage": 40, "beschreibung": "…"}
```

```json
{"konto": "testausweis – Stadtbibliothek Heilbronn", "ausgeliehen": [], "vorgemerkt": [], "merkzettel": []}
```

```json
{"beobachtet": [], "neu_verfuegbar": [], "status": "keine neuen"}
```

Bei `--json` steht auf stdout genau ein JSON-Objekt; Prompts, Warnungen und
Fortschritt gehen auf stderr. Usage-Fehler liefern mit `--json` ebenfalls genau
ein JSON-Objekt.

## Umgebungsvariablen

| Variable | Bedeutung |
|---|---|
| `ONLEIHE_API_BASE_URL` | ersetzt `https://api.onleihe.de` (Fake-Server, Tests) |
| `ONLEIHE_HEUTE` | nur Test: Datum `JJJJ-MM-TT` für Wartezeit und Datumsausgaben |
| `ONLEIHE_USER` | nur Agenten: Ausweisnummer, überschreibt die Config |
| `ONLEIHE_PASSWORD` | nur Agenten: Passwort, wird nicht gespeichert/geloggt |
| `XDG_CONFIG_HOME`, `XDG_STATE_HOME`, `XDG_CACHE_HOME` | Basen für Config/State/Cache |

## Pfade und Rechte

| Pfad | Inhalt | Rechte |
|---|---|---|
| `~/.config/onleihe-cli/config` | Standard-Verbund/-Bibliothek, Ausweisnummer, Tokens | Ordner 0700, Datei 0600 |
| `~/.local/state/onleihe-cli/state.json` | letzte Suche, Treffer-Nummern, Watch-Liste | Ordner 0700, Datei 0600 |
| `~/.cache/onleihe-cli/` | unkritischer Cache (z. B. Verbund-/Bibliotheksliste) | Ordner 0700 |

Die Config liegt nie im Repo und wird nie in Fixtures, Logs oder JSON-Fehlern
ausgegeben.

## Höflichkeit

User-Agent mit Repo-URL (`https://github.com/smlfg/onleihe-cli`), höchstens eine
Anfrage pro Sekunde, kein Massenabzug, keine Downloads, keine `drm-facade`-Aufrufe.
