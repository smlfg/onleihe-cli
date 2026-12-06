# UX-Gate Bericht

- Datum: 06.12.2026
- Repo: `onleihe-cli`
- Tool: `onleihe`
- Modus: voll

## Ergebnisse

| Prüfung | Kommando | Exit-Code | Ergebnis |
|---|---|---|---|
| UX-Check | `python3 tests/harness/ux_check.py .` | 0 | PASS |
| UX-Sitzungen | `python3 tests/harness/ux_session.py .` | 0 | PASS |

## ux_check

| ID | Ergebnis | Befund |
|---|---|---|
| UX00 | PASS | 55 Request(s) am Fake-Server, keine Fremdverbindung |
| UX01 | PASS | docs/UX.md: 3 Sitzungen, 1 formsteps |
| UX02 | PASS | Credential-Env ONLEIHE_PASSWORD, ONLEIHE_USER über `login` |
| UX03 | PASS | --help, --version und 10 Unterkommandos mit Exit 0 |
| UX04 | PASS | 10 Unterkommandos ohne Pflicht-Option statt positional |
| UX05 | PASS | 3 Sitzungen ohne JSON/Traceback im TTY |
| UX06 | PASS | Schnellstart: 6 Tool-Befehle, Installation passt |
| UX07 | PASS | 1 schreibende Sitzung(en) mit [j/N] |
| UX08 | PASS | alle formsteps in Reihenfolge und mit allen Feldern gesendet |
| UX09 | PASS | 1 schreibende Sitzung(en): Voraussetzungen vor [j/N] und Login-Felder vollständig |

## ux_session

| Sitzung | Lauf | Ergebnis | Befund |
|---|---|---|---|
| Installation und Login | 1 | PASS | OK |
| Verbund wählen, nach Namen suchen und Medium anzeigen | 1 | PASS | OK |
| Medium verbindlich vormerken | a (N) | PASS | OK |
| Medium verbindlich vormerken | b (j) | PASS | OK |
