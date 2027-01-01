# onleihe-cli

Die Onleihe 3.0 im Terminal: Bibliotheksverbund wählen, Katalog durchsuchen und
filtern, Medien mit Verfügbarkeit anzeigen, nach Login das Konto lesen, Medien
vormerken oder ausleihen und eine Watch auf frei werdende Titel setzen.

> Inoffiziell. Dieses Werkzeug gehört nicht zur divibib GmbH oder zur Onleihe.
> Nutzung nur mit einem eigenen Bibliotheksausweis und im Rahmen der jeweiligen
> Bibliotheksbedingungen.

## Schnellstart

```bash
pipx install git+https://github.com/smlfg/onleihe-cli
onleihe login
onleihe konto
onleihe verbund Heilbronn
onleihe suche "Gesang der Flusskrebse" --typ ebook
onleihe zeige 1
onleihe vormerken 1
```

`onleihe login` fragt Verbund oder Stadt, Bibliothek, Ausweisnummer und Passwort
interaktiv. Gespeicherte Angaben lassen sich mit Enter übernehmen. Das Passwort
wird verdeckt gelesen und nicht gespeichert.
`onleihe verbund Heilbronn` wählt den Verbund und fragt bei mehreren Treffern
nach der Bibliothek. Der technische Slug `heilbronnfranken` funktioniert weiter
als Alternative. `suche`, `zeige` und `verbuende` funktionieren ohne Login über
einen Gast-Token. `konto`, `merke`, `vormerken` und `ausleihen` brauchen eine
Anmeldung.

Die CLI erneuert ein abgelaufenes Zugriffstoken mit dem gespeicherten
Refresh-Token vor dem Aufruf. Meldet die Onleihe erst beim Aufruf HTTP 401,
versucht die CLI die Erneuerung und wiederholt den Aufruf höchstens einmal.
Bei einer Berechtigungsablehnung zeigt sie stattdessen einen Zugriffsfehler.
Mit `onleihe login refresh` kannst du die Erneuerung manuell auslösen.
Fehlt das Refresh-Token oder wird es abgelehnt, ist `onleihe login` erneut nötig.

## Befehle

### Verbünde und Bibliotheken

```bash
onleihe verbuende Heilbronn
onleihe verbund Heilbronn --bibliothek "Stadtbibliothek Heilbronn"
onleihe verbund heilbronnfranken --bibliothek "Stadtbibliothek Heilbronn"
```

`verbuende NAME` listet Verbund und Bibliotheken. `NAME` darf ein Namensteil des
Verbunds, der Stadt oder der Bibliothek sein. `verbund NAME` setzt den Standard;
bei mehreren Treffern wählt `--bibliothek` die Bibliothek, im Terminal erscheint
sonst eine nummerierte Auswahl. Der technische Verbund-Slug
`heilbronnfranken` bleibt als Alternative nutzbar.

### Suchen und filtern

```bash
onleihe suche "Gesang der Flusskrebse" --typ ebook
onleihe suche "Gesang der Flusskrebse" --verfuegbar --sprache de --limit 10
onleihe suche Owens --autor "Delia Owens" --sortierung titel
```

- `--typ ebook|eaudio|epaper|evideo`
- `--verfuegbar` – nur freie Treffer (clientseitig erzwungen)
- `--sprache de|en|fr|…`
- `--autor NAME` – Teiltreffer ohne Groß-/Kleinschreibung
- `--sortierung neu|titel|relevanz`
- `--limit N` – Default 20, maximal 100; Folgeseiten werden nachgeladen

Filter gelten vor dem Limit. Eine echte leere Trefferliste ist Erfolg mit
`anzahl: 0`; ein Quellhinweis im 200-Body ist dagegen ein Fehler.

### Medium anzeigen

```bash
onleihe zeige 1
onleihe zeige 67092f9be0c0253d151151e7
```

`zeige` nimmt die Nummer aus der letzten Suche oder eine Produkt-ID und zeigt
Titel, Autor, Verlag, Jahr, Medientyp, Verfügbarkeit, Wartezeit und
Beschreibung.

### Konto

```bash
onleihe konto
```

Zeigt Ausleihen mit Rückgabedatum, Vormerkungen mit Position und den Merkzettel.
Ohne Login endet der Befehl mit Exit 4 und dem Hinweis `onleihe login`.

### Merkzettel, vormerken, ausleihen, Watch

```bash
onleihe merke add 1
onleihe merke list
onleihe merke remove 1
onleihe vormerken 1
onleihe ausleihen 1
onleihe watch add 1
onleihe watch list
onleihe watch remove 1
onleihe watch
```

`merke add` nimmt eine Nummer aus der letzten Suche oder eine Produkt-ID.
`merke list` zeigt den Onleihe-Merkzettel. `merke remove` nimmt eine Nummer
aus `merke list` oder eine Produkt-ID. Beim Hinzufügen, Entfernen, Vormerken
und Ausleihen zeigt die CLI Titel, Autor und Medientyp und fragt im Terminal
`[j/N]`. Die Vorgabe ist Nein.
`--confirm` ersetzt die interaktive Bestätigung. `watch` meldet
`jetzt verfügbar: <Titel>` für beobachtete Medien.

### Zugang

```bash
onleihe login
onleihe logout
onleihe --version
onleihe --help
```

## Ausgabe

Im Terminal ist die Ausgabe lesbar, mit Datum `TT.MM.JJJJ` und Verfügbarkeit
`frei` oder `nicht verfügbar, Wartezeit ca. N Tage`. Mit `--json` – vor oder
nach dem Unterkommando – oder wenn stdout kein Terminal ist, kommt genau ein
JSON-Objekt. Prompts gehen auf stderr.

```bash
onleihe --json suche "Gesang der Flusskrebse" --typ ebook
onleihe suche "Gesang der Flusskrebse" --typ ebook --json
```

## Konfiguration und Datenschutz

- Standard-Verbund, Bibliothek, Ausweisnummer und Tokens liegen in
  `~/.config/onleihe-cli/config` (Ordner 0700, Datei 0600), nie im Repo.
- Letzte Suche und Watch-Liste liegen in `~/.local/state/onleihe-cli/state.json`.
- Für Agenten zusätzlich `ONLEIHE_USER` und `ONLEIHE_PASSWORD`. Das Passwort wird
  nicht gespeichert und nicht geloggt.
- `ONLEIHE_API_BASE_URL` ersetzt `https://api.onleihe.de` für Tests.
- `ONLEIHE_HEUTE=JJJJ-MM-TT` macht Wartezeiten und Datumsausgaben in Tests
  deterministisch.
- Kontodaten werden nur lokal angezeigt. Es gibt keine Downloads und keine
  DRM-Umgehung. Der User-Agent nennt die Repo-URL; es wird höchstens eine
  Anfrage pro Sekunde gestellt.

## Exit-Codes

| Code | Bedeutung |
|---|---|
| `0` | Erfolg, auch echte leere Trefferliste |
| `1` | Nicht gefunden oder fachlicher Fehler (404, 410, 3xx, 200 ohne Daten) |
| `2` | Usage/Config: fehlender Verbund, ungültiger Filterwert, fehlende Bestätigung |
| `3` | Netz-/Quellfehler: HTTP 5xx, 401 nach Token-Erneuerung, Quellhinweis |
| `4` | Login fehlt, ist abgelaufen oder der Kontozugriff wurde verweigert |

Jeder Fehler nennt den nächsten Schritt. Es gibt keine Tracebacks, auch nicht
bei Strg+C oder EOF.

## Entwicklung

Die UX-Spec steht in [docs/UX.md](docs/UX.md), die Anforderungen in
[ANFORDERUNGEN.md](ANFORDERUNGEN.md) und das Schnittstellenversprechen in
[INTERFACE.md](INTERFACE.md). Das UX-Gate läuft mit:

```bash
python3 tests/harness/ux_check.py . --spec-only
```

Die Akzeptanztests liegen unter `tests/acceptance/` und laufen gegen den
Fake-Server:

```bash
python3 -m pytest tests/acceptance -q
```

## Lizenz

MIT, Copyright smlfg. Siehe [LICENSE](LICENSE).
