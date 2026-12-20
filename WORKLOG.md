# Worklog

## 2026-12-20 – Öffentlicher Einstieg in die private Anlageninstallation

- `install.sh` prüft Debian 13 amd64, startet den Installer über sudo und
  ergänzt bei Bedarf die Download-Werkzeuge. `install.py` führt durch
  Auswahl der Kasseninstallation oder des Assistenten, verdeckte Token-Abfrage,
  Versionsauswahl und Bestätigung. Der private Checkout wird mit dem
  annotierten GitHub-Tag abgeglichen. Der Token wird erst nach Bestätigung
  für spätere Updates abgelegt.
- `README.md` zeigt den kopierbaren Einstieg und die Aufteilung zwischen
  Kasse, Kartenimage und Pi-Terminal. `VERSION` kennzeichnet Ausgabe 1.0.0.
- `test_install.py` prüft Versionsvorschlag, Tag-Abgleich,
  Token-Dateirechte und Verhalten beim Abbruch vor dem Installationsstart.
