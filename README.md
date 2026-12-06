# onleihe-cli

Die Onleihe 3.0 im Terminal: Bibliotheksverbund wählen, Katalog durchsuchen und filtern, Medien mit Verfügbarkeit anzeigen, nach Login das Konto lesen, Medien vormerken oder ausleihen und eine Watch auf frei werdende Titel setzen.

> Inoffiziell. Dieses Werkzeug gehört nicht zur divibib GmbH oder zur Onleihe. Nutzung nur mit einem eigenen Bibliotheksausweis und im Rahmen der jeweiligen Bibliotheksbedingungen.

## Schnellstart

```bash
pipx install git+https://github.com/smlfg/onleihe-cli
onleihe login
onleihe verbund heilbronnfranken
onleihe suche "Gesang der Flusskrebse" --typ ebook
onleihe zeige 1
onleihe vormerken 1
onleihe konto
```

`onleihe verbund heilbronnfranken` wählt den Verbund und fragt nach der Bibliothek. `suche`, `zeige` und `verbuende` funktionieren ohne Login über einen Gast-Token. `login` fragt Verbund, Bibliothek, Ausweisnummer und Passwort interaktiv; das Passwort wird nicht angezeigt. `konto`, `vormerken` und `ausleihen` brauchen eine Anmeldung.

## Funktionen

- `onleihe verbuende [NAME]` – Verbünde und Bibliotheken per Namensteil finden.
- `onleihe verbund NAME` – Standard-Verbund und Bibliothek wählen.
- `onleihe suche BEGRIFF [--typ ebook|eaudio|epaper|evideo] [--verfuegbar] [--sprache de] [--autor NAME] [--sortierung neu|titel|relevanz] [--limit N]` – Katalog durchsuchen.
- `onleihe zeige NR|ID` – Medium mit Autor, Verlag, Jahr, Verfügbarkeit und Beschreibung anzeigen.
- `onleihe konto` – ausgeliehene, vorgemerkte und gemerkte Medien lesen.
- `onleihe vormerken NR|TITEL` – Medium nach Bestätigung vormerken.
- `onleihe ausleihen NR|TITEL` – Medium nach Bestätigung ausleihen.
- `onleihe watch add NR`, `onleihe watch list`, `onleihe watch remove NR` und `onleihe watch` – melden, wenn ein beobachtetes Medium verfügbar wird.
- `onleihe login` / `onleihe logout` – Zugang verwalten.
- `onleihe --version`, `onleihe --help` – Version und Hilfe.

Die Ausgabe ist im Terminal lesbar (Tabelle, „frei“ oder „Wartezeit ca. N Tage“, Datum `TT.MM.JJJJ`). Mit `--json` oder wenn stdout kein Terminal ist, kommt JSON.

## Konfiguration und Datenschutz

- Zugang und Tokens liegen in `~/.config/onleihe-cli/config` (Ordner 0700, Datei 0600), nie im Repo.
- Für Agenten zusätzlich `ONLEIHE_USER` und `ONLEIHE_PASSWORD`.
- Basis-URL für Tests: `ONLEIHE_API_BASE_URL`.
- Datumsabhängige Tests: `ONLEIHE_HEUTE=JJJJ-MM-TT`.
- Kontodaten werden nur lokal angezeigt. Es gibt keine Downloads und keine DRM-Umgehung.

## Entwicklung

Die UX-Spec steht in [docs/UX.md](docs/UX.md). Das UX-Gate läuft mit:

```bash
python3 tests/harness/ux_check.py . --spec-only
```

Lizenz: MIT, Copyright smlfg.
