# 2026-12-23 – Geplante Terminalaktivierung (1.5.0)

- `terminal-command.sh` leitet die eigenständigen Befehle `--schedule-update` (optionaler exakter Zieltag) und `--update-status` an den Terminal-Servicehelfer weiter. `install.sh` erklärt die neuen Befehle und lässt den exakt zielgebundenen, bereits bestätigten root-Auftrag des Servicehelfers ohne TTY passieren. `VERSION`, `README.md` und `test_install.py` nachgeführt. 13 Installer-Tests einschließlich tatsächlicher Shell-Weitergabe in ein temporäres Hilfsprogramm bestanden; Bash-Syntax geprüft. Veröffentlichung und Installation dieses Entwicklungsstands sind noch offen.

# 2026-12-23 – Servicebereich (1.4.0)

- `install.py`, `install.sh`, `VERSION`, `test_install.py` und `README.md`: Bestätigte, explizite Terminal-Updateziele aus dem Servicebereich unterstützen. Der vorhandene GitHub-Zugang und die genaue HTTPS-Serverversion werden geprüft; die getrennte Vorbereitung und Aktivierung bleiben erhalten. Zwölf Installer-Tests lokal bestanden, einschließlich expliziter Ziel- und Bestätigungsparameter.

# Worklog

## 2026-12-21 – Terminal- und Installer-Version vergleichen (1.3.0)

- `install.py`, `install.sh` und `terminal-command.sh` unterstützen die lesende Terminalprüfung mit installiertem Stand, neuester stabiler Anlagenfreigabe, Status und erforderlichem Serverstand. Die Version des öffentlichen Installers wird ebenfalls mit den veröffentlichten Tags verglichen. Die Prüfung verwendet das Manifest des annotierten Anlagen-Tags und die vorhandene Token-Datei.
- Beim regulären Pi-Start werden die Befehle nach der Installer-Selbstaktualisierung bei vorhandener Installation nachgerüstet. Identische Starter werden nicht erneut installiert. Die reine Versionsprüfung hat keinen Dienstwechsel, keine Paketvorbereitung und keinen Token-Schreibzugriff.
- `VERSION`, `README.md` und `test_install.py` aktualisiert. Elf öffentliche Installer-Tests lokal bestanden, darunter ältere, aktuelle und neuere Terminalstände und der Abbruch vor jeder Aktivierung.

## 2026-12-21 – Installer-Selbstaktualisierung und direkte Terminalbefehle (1.2.0)

- `install.py` prüft unveränderte Checkouts des offiziellen öffentlichen Repositories auf einen neueren stabilen annotierten Tag, verifiziert Git-Referenz und Paketversion und setzt den ursprünglichen Aufruf nach dem Fast-Forward fort. Lokale Änderungen bleiben erhalten.
- `install.sh`, `install.py` und `terminal-command.sh` bieten direkte Terminalaktionen sowie den getrennten Einbau der Befehle auf bestehenden ZIP-Installationen. Ein Terminalwechsel verwendet weiterhin Manifest, HTTPS-Prüfung, Vorbereitung und die bestätigte Aktivierung des bisherigen Menüs.
- `VERSION`, `README.md` und `test_install.py` aktualisiert. Zehn Tests bestanden, einschließlich eines echten Git-Updates aus einem flachen Checkout auf einen neueren annotierten Tag und Prüfung der unveränderten direkten Argumente.

## 2026-12-21 – Installer beenden (1.1.1)

- `install.py` bietet **q zum Abbrechen** in der Terminal-, Debian-,
  Komponenten- und Versionsauswahl an. Es beendet den Installer mit Status 0.
  Am Terminal-Hauptmenü wird dabei kein GitHub-Token abgefragt und keine
  Installation oder Aktivierung gestartet.
- `VERSION`, `README.md` und `test_install.py` aktualisiert. Acht
  Installer-Tests bestanden. Der neue Test prüft den Abbruch eines bestehenden
  Terminals vor GitHub-Zugriff und Dienstwechsel.

## 2026-12-21 – Fester Installer-Pfad

- `README.md` zeigt den stabilen Ablageort `/opt/schrankeninstaller`,
  Aufruf, einmalige Umbenennung bestehender Checkouts und Fast-Forward-Update.
  Diese Dokumentationsänderung benötigt keine neue Softwareversion.

## 2026-12-21 – Komponentenauswahl und Raspberry-Pi-Einstieg (1.1.0)

- `install.sh` erkennt Debian 13 amd64 und Raspberry Pi OS Bookworm/Trixie. `install.py` führt auf Debian durch die freie Komponentenauswahl und auf dem Pi durch Erstinstallation, Vorbereitung, bestätigte Aktivierung, Rücksicherung und Provisionierung. Die Freigabe bindet Terminal-Quell-Tag, Commit, Serverversion und HTTPS/API V2 zusammen. Vorbereitungsdaten und Token werden root-privat verwaltet.
- `README.md`, `VERSION` und `test_install.py` nachgeführt. Sieben Installer-Tests unter Debian 13 bestanden. Die echten Aufnahmen zeigen die Pi-Erstinstallation bis zum Installationsbeginn und den Wechsel 3.17.1 auf 3.18.0 einschließlich Rücksicherung in einer isolierten ARM64-Umgebung mit Hardware-Testdienst. Der HTTPS-Healthcheck lief gegen den echten freigegebenen Server 2.23.1. Die Anmeldedaten wurden verdeckt eingegeben.
- Auf Nutzerfreigabe nur den öffentlichen Installer 1.1.0 veröffentlichen. Für Stuhr den fest getaggten GitHub-Checkout sowie ein separates Archiv der drei Laufzeitdateien bereitstellen. Auf den Pis kann der Installer neben dem aktiven Terminal abgelegt und mit der Hilfe geprüft werden. Der Terminaldienst wird dabei weder aktualisiert noch neu gestartet. Abnahme an physischer Pi-Hardware steht aus.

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
