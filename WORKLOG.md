# Worklog

## 2026-12-20 – UTF-8 für die geführte Installation (1.0.1)

- `install.sh` prüft die Locale nach dem Wechsel auf root, verwendet bei
  Bedarf `C.UTF-8` und setzt die Python-Ein- und -Ausgabe ausdrücklich auf
  UTF-8. Damit gilt die Kodierung auch für die aufgerufenen Installationsprogramme.
- `test_install.py` prüft zusätzlich die Umlauttexte der Versionsauswahl.
  Alle vier Tests lokal und auf Debian 13 amd64 bestanden. Den Programmeinstieg
  mit Locale `C` und `C.UTF-8` sowie erzwungener Latin-1-Python-Umgebung
  geprüft. Versionsauswahl, Eingabeaufforderung, Ausgabe aller deutschen
  Umlaute und des ß sowie die Kodierung eines Python-Unterprozesses bestanden.
  Die temporäre Testumgebung wurde entfernt. `README.md` und `VERSION`
  nachgeführt.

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
