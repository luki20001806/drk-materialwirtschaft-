# Quellcode der Web-App

`index.html` im Hauptordner wird **gebaut**, nicht von Hand bearbeitet.

- `base.html` – die ursprüngliche App (aus Claude), unverändert
- `modules/` – alle Erweiterungen (Rollen, Handy-Leiste, Verpflegung, EGB-Konzept, Planer, 3D-Beladung, Stützhilfe …) und `design.css` (Erscheinungsbild, wird zuletzt eingefügt)
- `modules/regal.js`, `modules/regal.css` – Reiter „Lagerregal“ (Server: `../schema_regal.sql`, Gerät: `../regal/`)
- `build.py` – setzt alles zusammen: `python3 src/build.py` schreibt `../index.html`

Jeder Bauschritt prüft, dass die zu ersetzende Textstelle genau einmal vorkommt. Bricht der Bau ab, passt ein Schritt nicht mehr zur Vorlage.
