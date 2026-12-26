# Lagerregal: Kisten automatisch erfassen

Funk-Tags in den Verpflegungsboxen, ein Terminal am Regal und der Reiter „Lagerregal“ in der App.
**Einstieg: [anleitung/Bauanleitung.pdf](anleitung/Bauanleitung.pdf)**

| Ordner | Inhalt |
| --- | --- |
| `anleitung` | Bauanleitung mit Stückliste (HTML und PDF) |
| `terminal` | Programm für den Raspberry Pi, `install.sh`, `flash_tag.sh`, Tests |
| `tag-firmware` | Programm für den selbst gebauten Funk-Tag (nRF52832), fertig als `kisten-tag.hex` |
| `platinen` | KiCad-Dateien, Gerber-ZIPs und Stücklisten, erzeugt mit `bau.py` |
| `gehaeuse` | STL zum Drucken, STEP zum Ändern, erzeugt mit `bau.py` (CadQuery) |
| `../schema_regal.sql` | Tabellen und Funktionen, einmal im Supabase SQL Editor ausführen |

Probebetrieb ohne App und Datenbank: `sudo bash install.sh probe`. Tests: `cd terminal && python3 -m pytest tests/test_logik.py tests/test_probe.py`. Der Durchlauf bis zur Datenbank braucht ein lokales Postgres, siehe `tests/integration.py`.

Noch nicht an echter Hardware getestet: Funkreichweite, Batterielaufzeit, Platinen und Druckteile sind bisher nur gerechnet oder simuliert.
