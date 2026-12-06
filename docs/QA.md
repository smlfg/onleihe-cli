# Pflicht-QA onleihe-cli

- Datum: 06.12.2026
- Version: `onleihe 0.1.0`
- Commit: `3c38e88` (`docs(ux): UX-Gate-Bericht`)
- Nachprüfung: 06.12.2026 nach Fix `00adbe2` (`fix: Autor-Filter clientseitig als Teiltreffer anwenden`)
- Frische Installation: `pipx install git+https://github.com/smlfg/onleihe-cli` in `./scratch/pipx`, Protokoll `scratch/qa/pipx-install.log`
- Aufruf ausschließlich über `PATH=$PWD/scratch/pipx/bin:$PATH`; installierte Quelle stimmt Datei für Datei mit `src/onleihe/` überein.
- Alle echten Zugriffe waren lesend (Gast-Token). Login, Konto und schreibende Aktionen wurden live nicht ausgeführt, weil kein Konto freigegeben ist; dafür lief der komplette Schnellstart gegen `tests/harness/fake_server.py`.

## Prüfungen

| Prüfung | Befehl | Erwartet | Ergebnis | Beleg (gekürzt) |
|---|---|---|---|---|
| Frische Installation | `pipx install git+https://github.com/smlfg/onleihe-cli` | `onleihe` installiert, 0.1.0 | OK | `pipx-install.log`: `installed package onleihe-cli 0.1.0` |
| Befehl über PATH | `onleihe --version` | `onleihe 0.1.0`, Exit 0 | OK | `onleihe 0.1.0` |
| Schnellstart Login (Fake) | `onleihe login` im PTY | Prompts, Erfolg | OK | `scratch/qa/3_login_pty.log` |
| Schnellstart Konto (Fake) | `onleihe konto` | Ausleihen, Vormerkungen, Merkzettel | OK | `4_konto_pty.log`: `Konto: testausweis …`, `Ausgeliehen (1/15):`, `Vorgemerkt (1/10):`, `Merkzettel (2):` |
| Schnellstart Verbund (Fake) | `onleihe verbund heilbronnfranken` | Standard gesetzt | OK | `5_verbund_pty.log`: `Standard: Stadtbibliothek Heilbronn – Verbund Heilbronn` |
| Schnellstart Suche (Fake) | `onleihe suche "Gesang der Flusskrebse" --typ ebook` | Treffer 1 korrekt | OK | `6_suche_pty.log`: `1) Der Gesang der Flusskrebse – Delia Owens (eBook, 2019)` |
| Schnellstart Zeige (Fake) | `onleihe zeige 1` | Detailzeilen | OK | `7_zeige_pty.log`: `Titel: Der Gesang der Flusskrebse`, `Verlag: Carl Hanser …` |
| Schnellstart Vormerken `N` (Fake) | `onleihe vormerken 1`, Antwort `N` | Nichts gesendet, Exit 0 | OK | `8_vormerken_n_pty.log`: `Abgebrochen, nichts gesendet.` |
| Schnellstart Vormerken `j` (Fake) | `onleihe vormerken 1`, Antwort `j` | Alle Schritte gesendet, bestätigt | OK | `9_vormerken_j_pty.log`: `Vormerkung bestätigt: Der Gesang der Flusskrebse (Position 4)` |
| Login EOF | `onleihe login`, Strg+D am ersten Prompt | Exit 130, kein Traceback | OK | `10_login_eof_pty.log`: `Eingabe beendet. Nichts gesendet.` |
| Login falscher Verbund | `onleihe login`, Verbund `falsch` | Exit 1, nächster Schritt | OK | `11_login_falsch_pty.log`: `Verbund 'falsch' nicht gefunden.` / `Nächster Schritt: onleihe verbuende NAME` |
| Login Strg+C | `onleihe login`, Strg+C am ersten Prompt | Exit 130, kein Traceback | OK | `12_login_ctrlc_pty.log`: `Abgebrochen. Nichts gesendet.` |
| Live Verbünde | `onleihe verbuende heilbronnfranken` | Verbund + 45 Bibliotheken | OK | `scratch/qa/live/verbuende.out`: `Verbund Heilbronn`, `Stadtbibliothek Heilbronn` |
| Live Verbund wählen | `onleihe verbund heilbronnfranken --bibliothek "Stadtbibliothek Heilbronn"` | Standard gespeichert | OK | `verbund.out`: `library_id 6964fc789d468a92eb935aa2` |
| Live Suche + Typfilter | `onleihe suche "Gesang der Flusskrebse" --typ ebook --limit 100 --json` | 8 eBooks, erster Treffer korrekt | OK | `suche_ebook.json`: 8 Treffer, alle `eBook`, erster `Der Gesang der Flusskrebse` |
| Filter `--typ` über alle Treffer | derselbe Befehl | kein Treffer mit anderem Typ | OK | `suche_ebook.json`: 8/8 `E_BOOK` |
| Filter `--verfuegbar` über alle Treffer | `… --verfuegbar --limit 100 --json` | nur freie Treffer | OK | `suche_verfuegbar.json`: 3/3 `verfuegbar: true` |
| Filter `--sprache de` über alle Treffer | `… --sprache de --limit 100 --json` | nur `ger` | OK | `suche_sprache.json`: 8/8 `sprache: ["ger"]` |
| Filter `--autor` exakt | `… --autor "Delia Owens" --limit 100 --json` | 1 Treffer | OK | `suche_autor.json`: `anzahl: 1`, `Delia Owens` |
| Filter `--autor` Teiltreffer/klein | `… --autor owens` bzw. `--autor "delia owens"` | 1 Treffer (Teiltreffer, ohne Groß/Klein) | OK (nach Fix 00adbe2) | `autor_owens.json`, `autor_lower_exact.json`, `autor_upper_exact.json`: je `anzahl: 1`, `Delia Owens` |
| Sortierung `titel` | `… --sortierung titel --limit 10 --json` | alphabetisch | OK | `suche_sort_titel.json`: `Das Porzellanzimmer`, `Der Einsiedlersommer`, … |
| Sortierung `neu` | `… --sortierung neu --limit 10 --json` | Jahr absteigend | OK | `suche_sort_neu.json`: 2026, 2026, 2025, 2024, … |
| Limit liefert genau N | `onleihe suche "Liebe" --limit 5 --json` | 5 eindeutige Treffer | OK | `suche_liebe5.json`: `anzahl: 5` |
| Filter vor Limit | `onleihe suche "Liebe" --verfuegbar --limit 5 --json` | 5 Treffer, alle frei | OK | `suche_liebe_verf5.json`: 5/5 `verfuegbar: true` |
| Detail per Nummer | `onleihe zeige 1` im TTY | Titel, Autor, Verlag, Jahr, Typ, Verfügbarkeit, Beschreibung | OK | `scratch/qa/live/zeige_tty.log` |
| Detail per ID | `onleihe zeige 67092f9be0c0253d151151e7 --json` | korrekte Detaildaten | OK | `zeige_id.json`: `Der Gesang der Flusskrebse`, 2019, 40 Tage |
| Detail nicht gefunden | `onleihe zeige 000000000000000000000000 --json` | Exit 1, nächster Schritt | OK | `err_id.out`: `Medium … nicht gefunden.` / `onleihe suche "TITEL"` |
| Echte leere Suche | `onleihe suche "qwxzvbnmplkjhg" --json` | Exit 0, `anzahl: 0` | OK | `leer.out`: `{"anzahl": 0, "treffer": []}` |
| Fehlender Verbund | leeres HOME, `onleihe suche Gesang` | Exit 2, `onleihe verbund NAME` | OK | `err_verbund.out` und `err_verbund_tty.log` |
| Ungültiger Typ | `onleihe suche Gesang --typ pdf` | Exit 2, erlaubte Werte | OK | `err_typ.out` / `err_typ_tty.log` |
| Ungültige Sprache | `onleihe suche Gesang --sprache zz` | Exit 2, erlaubte Werte | OK | `err_sprache.out` |
| Ungültiges Limit | `onleihe suche Gesang --limit 0` | Exit 2, erlaubte Werte | OK | `err_limit.out` |
| Netzfehler | `ONLEIHE_API_BASE_URL=http://127.0.0.1:9 onleihe suche Gesang` | Exit 3, nächster Schritt, kein Traceback | OK | `err_netz.out` / `err_netz_tty.log` |
| Konto ohne Login | leeres HOME, `onleihe konto` | Exit 4, `onleihe login` | OK | `empty_konto.out`: `Login fehlt – onleihe login.` |
| Schreibaktion ohne Login | leeres HOME, `onleihe vormerken 1` / `ausleihen 1` | Exit 4, `onleihe login` | OK | `empty_vormerken_1.out`, `empty_ausleihen_1.out` |
| Watch add/list/remove | `watch add 1`, `watch list`, `watch remove 1` (live) | idempotent, lokaler Zustand | OK | `watch_add2a.json`, `watch_add2b.json` (`bereits beobachtet`), `watch_remove2.json` |
| Watch Lauf | `onleihe watch --json` (live) | `keine neuen` bzw. `jetzt verfügbar` | OK | `watch_run.json`: `keine neuen`; `watch_avail_run.json`: `jetzt verfügbar` |
| JSON vor/nach Unterkommando | `onleihe --json suche …` vs. `onleihe suche … --json` | je genau ein gleiches JSON-Objekt | OK | `json_vor.out` = `json_nach.out` |
| JSON weitere Kommandos | `login`, `konto`, `verbund`, `verbuende`, `watch list`, `logout` (Fake) | je genau ein JSON-Objekt | OK | `scratch/qa/fj_*.out`, alle `json.load` erfolgreich |
| TTY-Text statt JSON | `script -qec "onleihe suche …"`, `… zeige 1` | lesbarer Text, kein JSON | OK | `suche_tty.log`, `zeige_tty.log` |
| `--help` / `--version` | global und alle 10 Unterkommandos | Exit 0 | OK | `help.out`, `onleihe 0.1.0` |
| Namensauflösung Bibliothek | `--bibliothek "stadtbibliothek heilbronn"`, `"Heilbronn"`, `"Stadtbücherei Künzelsau"` | Bibliothek gefunden | OK | `name_lower.out`, `name_partial.out`, `name_umlaut.out` |
| Rechte Config | `stat` auf `…/onleihe-cli` und `config` | Ordner 0700, Datei 0600 | OK | `700` / `600` |
| Keine Tracebacks | alle PTY-/Live-Logs | kein `Traceback` | OK | `grep` über `scratch/qa/**/*.log`, `*.err`, `*.out` |
| Testsuite | `scratch/venv/bin/pytest -q` | grün | OK | `101 passed, 14 warnings in 141.61s` (nach Fix `00adbe2`) |

Zählung: **45 OK / 45 Prüfungen**, 0 FAIL.

## Behobene FAILs

1. `--autor` liefert bei Teiltreffern und abweichender Groß-/Kleinschreibung 0 Treffer, obwohl die Suche ohne Filter den Autor findet. Behoben in `00adbe2`: Der Autor wird nicht mehr als exakter `authors_fullName`-PostFilter an die Quelle gesendet, sondern clientseitig über die nachgeladenen Seiten als Teiltreffer ohne Groß-/Kleinschreibung gefiltert.
   - Beleg nach Fix: `onleihe suche "Gesang der Flusskrebse" --typ ebook --autor owens --limit 100 --json` → `anzahl: 1` (`Delia Owens`).
   - Beleg nach Fix: `--autor "delia owens"` und `--autor "DELIA OWENS"` → je `anzahl: 1`; ohne Filter weiterhin 8 Treffer.
   - Regressionstests: `tests/test_cli.py` und `tests/acceptance/test_filter_limit.py` prüfen, dass kein `authors_fullName`-PostFilter gesendet wird und Teiltreffer/Groß-/Kleinschreibung clientseitig greifen.

## Beobachtungen (kein FAIL)

- Bibliotheksnamen mit ASCII-Ersatz für Umlaute („Stadtbuecherei Kuenzelsau“) werden nicht aufgelöst. Die Meldung ist klar und nennt mit `onleihe verbuende NAME` den nächsten Schritt; exakte Umlaute, Groß-/Kleinschreibung und Teilnamen funktionieren.
- Live-Login, `konto` und die schreibenden Aktionen (`vormerken`, `ausleihen`) wurden nicht gegen ein echtes Konto ausgeführt, weil keines freigegeben ist. Der komplette Schnellstart lief gegen den Fake-Server; die Formsteps sind laut `docs/UX.md` synthetisch.
- Die Seitengrenzen-Logik (Filter vor Limit, Seite 2) ist durch `tests/acceptance/test_filter_limit.py` mit einer live mitgeschnittenen Seite-2-Fixture abgedeckt; live wurde `--limit 100` mit allen 8 Treffern geprüft.
