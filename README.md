# Schrankeninstaller

Auf Debian 13 (amd64) als Benutzer mit sudo-Rechten im gewünschten Arbeitsverzeichnis ausführen.

```bash
git clone https://github.com/moebius91/schrankeninstaller.git && cd schrankeninstaller && ./install.sh
```

In einem bereits vorhandenen, leeren Zielordner kannst du direkt dorthin klonen.

```bash
git clone https://github.com/moebius91/schrankeninstaller.git . && ./install.sh
```

Der Installer fragt, ob du die komplette Kasse oder nur den Updateassistenten
einrichten möchtest. Für den privaten Download brauchst du einen GitHub-Token
mit Lesezugriff auf `moebius91/schrankenzentrale`. Gib ihn ein, sobald der
Installer verdeckt danach fragt. Ein bereits eingerichteter Token wird
wiederverwendet. Der Installer schlägt die neueste stabile Anlagenversion vor.
Du kannst eine andere veröffentlichte Version wählen. Vor dem Start siehst du
die Auswahl und bestätigst sie.

Die Ausgaben und Eingaben der Installation verwenden UTF-8. Auf Debian
wechselt der Installer bei Bedarf für seinen Prozess und die aufgerufenen
Programme zu `C.UTF-8`. Das Terminal beziehungsweise der SSH-Client muss
UTF-8 anzeigen.

Die komplette Kasse enthält Server, GUI und ALPR. Das Pi-Image dient zum
Schreiben der SD-Karten. Der Terminaldienst läuft auf dem Raspberry Pi.

Die privaten Pakete und die Prüfung ihrer Prüfsummen übernimmt der Installer
des ausgewählten Anlagenreleases. Der Token wird für spätere Updates in
`/etc/schrankenanlage/github-token` mit Modus `0600` für root abgelegt.
Bei installiertem Anlagenrelease bietet dieser Einstieg die eigenständige
Aktualisierung des Assistenten an.
