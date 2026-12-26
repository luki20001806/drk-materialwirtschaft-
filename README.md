# DRK Materialwirtschaft

Web-App des DRK-Ortsvereins Bad Urach: Fahrzeuge, Geräte & Material, Prüfungen, Mängel, Verpflegung, Einsätze mit Lagekarte.

- Läuft im Browser auf iPhone, Android und PC und lässt sich als App installieren (Home-Bildschirm).
- Anmeldung und Daten liegen bei Supabase (Region Frankfurt). Neue Nutzer registrieren sich selbst und werden in der App unter Einstellungen → Benutzer & Rollen freigeschaltet.
- `config.js`: Supabase-Projekt-URL und öffentlicher Schlüssel (publishable key). Kein geheimer Schlüssel im Code.
- `schema.sql`, `schema_rechte.sql`, `schema_passwort.sql`, `schema_sicherheit.sql`: Tabellen, Rechte und Zeilenregeln für Supabase. Der Reihe nach im SQL Editor von Supabase ausführen; jedes Skript kann gefahrlos erneut laufen.
- `schema_regal.sql`: zusätzlich für das Terminal am Lagerregal, vor oder nach `schema_sicherheit.sql`.
- `index.html` wird aus `src/` gebaut (`python3 src/build.py`), siehe `src/README.md`.
- `vendor/`: verwendete Bibliotheken (Supabase, jsPDF, qrcode-generator, pdf.js), lokal statt aus fremden Quellen.
- Sicherung: Der kostenlose Supabase-Tarif sichert nicht selbst. In der App unter Einstellungen → Sicherung etwa monatlich eine Datei herunterladen.
- Kartendaten Bad Urach: © OpenStreetMap-Mitwirkende (ODbL), Overture Maps.
