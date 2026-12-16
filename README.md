# DRK Materialwirtschaft

Web-App des DRK-Ortsvereins Bad Urach: Fahrzeuge, Geräte & Material, Prüfungen, Mängel, Verpflegung, Einsätze mit Lagekarte.

- Läuft im Browser auf iPhone, Android und PC und lässt sich als App installieren (Home-Bildschirm).
- Anmeldung und Daten liegen bei Supabase (Region Frankfurt). Neue Nutzer registrieren sich selbst und werden in der App unter Einstellungen → Benutzer & Rollen freigeschaltet.
- `config.js`: Supabase-Projekt-URL und öffentlicher Schlüssel (publishable key). Kein geheimer Schlüssel im Code.
- `schema.sql` / `schema_rechte.sql`: Tabellen, Rechte und Zeilenregeln für Supabase.
- Kartendaten Bad Urach: © OpenStreetMap-Mitwirkende (ODbL), Overture Maps.
