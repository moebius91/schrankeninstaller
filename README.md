# Schrankeninstaller

## Debian 13

Auf Debian 13 (amd64) als Benutzer mit sudo-Rechten im gewünschten Arbeitsverzeichnis ausführen.

```bash
git clone https://github.com/moebius91/schrankeninstaller.git && cd schrankeninstaller && ./install.sh
```

In einem bereits vorhandenen, leeren Zielordner kannst du direkt dorthin klonen.

```bash
git clone https://github.com/moebius91/schrankeninstaller.git . && ./install.sh
```

Der Installer bietet die komplette Kasse, den eigenständigen Updateassistenten
und die freie Komponentenauswahl an. Bei freier Auswahl die gewünschten Nummern
eingeben, zum Beispiel `1 3` für Server und ALPR. Das Pi-SD-Karten-Image ist
mit mindestens der GUI auswählbar. Teilsysteme benötigen ein Anlagenrelease
mit Setup ab 1.16.0.

Für den privaten Download brauchst du einen GitHub-Token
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
Eine GUI ohne lokalen Server fragt dessen HTTPS-Adresse, öffentliches
CA-Zertifikat und installierte Serverversion ab. Ein Server ohne lokales ALPR
kann bei der Einrichtung einen externen ALPR-Endpunkt erhalten. Der bisherige
Kassen-Updateassistent unterstützt Gesamtupdates auf vollständigen Kassen
und freigegebene Einzelupdates bei einem lokalen Server-GUI-Paar.

Die privaten Pakete und die Prüfung ihrer Prüfsummen übernimmt der Installer
des ausgewählten Anlagenreleases. Der Token wird für spätere Updates in
`/etc/schrankenanlage/github-token` mit Modus `0600` für root abgelegt.
Bei installiertem Anlagenrelease bietet dieser Einstieg die eigenständige
Aktualisierung des Assistenten an.

## Raspberry Pi OS

Auf dem Raspberry Pi mit Bookworm oder Trixie denselben Einstieg ausführen.

```bash
git clone https://github.com/moebius91/schrankeninstaller.git && cd schrankeninstaller && ./install.sh
```

Der Installer erkennt die Pi-Rolle. Der GitHub-Token benötigt für diesen Weg
Lesezugriff auf `moebius91/schrankenzentrale` und
`moebius91/schrankeneinausfahrt`. Bei der Erstinstallation das Anlagenrelease,
den Server, dessen CA-Zertifikat, Gerätezugang, Standort, Einfahrt oder
Ausfahrt und das Hardwareprofil wählen. Die Serverversion muss der
freigegebenen Kombination im Anlagenrelease entsprechen. Solange der Server
seine genaue Softwareversion nicht über eine API meldet, wird sie auf dem
Server abgelesen und bei der Einrichtung eingegeben. Der Assistent prüft
zusätzlich HTTPS und API V2.

Bei einem eingerichteten Terminal denselben Installer erneut starten.
Die Auswahl bietet ein geführtes Update, getrennte Vorbereitung und
Aktivierung, Rücksicherung und die Geräteprovisionierung. Ein vorbereiteter
Stand bleibt bei laufendem Terminal gespeichert. Die Aktivierung erfordert
ein bestätigtes Wartungsfenster. Bei Bedarf den Einstieg zum Rückweg aufrufen.

Ab Installer 1.1.1 beendet **q** die Menü- und Versionsauswahl direkt.
Ab Installer 1.2.0 prüft der Start einen unveränderten Checkout auf
neuere stabile GitHub-Tags und setzt den ursprünglichen Aufruf danach fort.
Vorhandene lokale Änderungen bleiben erhalten.

Ab Installer 1.3.0 können vorhandene V2-Terminals den installierten
Terminal- und Installerstand mit der neuesten veröffentlichten Freigabe
vergleichen. Die Abfrage zeigt die für ein Terminalupdate benötigte
Serverversion. Das Terminalprogramm und der Installer werden beim Prüfen
nicht gewechselt. Ein regulärer Updateaufruf aktualisiert bei Bedarf den
Installer und bringt den lokalen Befehlsstarter auf den aktuellen Stand.

```bash
sudo schrankenanlage --check-update
```

```bash
./install.sh --rollback
```

Ein vorhandener ungeeigneter Terminal-Downloadtoken kann geführten Ersatz
erhalten. Die Gerätezugänge bleiben in der Terminalkonfiguration.

### Nur den Installer auf einem vorhandenen Pi bereitstellen

Der folgende Befehl legt den Installer unter `/opt/schrankeninstaller`
ab und zeigt die Hilfe.
Der Terminaldienst läuft dabei mit seiner installierten Version weiter.

```bash
sudo git clone --depth 1 https://github.com/moebius91/schrankeninstaller.git /opt/schrankeninstaller && /opt/schrankeninstaller/install.sh --help
```

Einen bestehenden Checkout unter `/opt/schrankeninstaller-1.1.0` einmal
umbenennen.

```bash
test ! -e /opt/schrankeninstaller && sudo mv -T /opt/schrankeninstaller-1.1.0 /opt/schrankeninstaller
```

Auf Pi oder Debian den abgelegten Installer aus dem öffentlichen Repository
aktualisieren. Dieser Schritt aktualisiert die Dateien im Checkout.

```bash
sudo git -C /opt/schrankeninstaller pull --ff-only origin main
```

Auf einer Kasse danach bei Bedarf den Installer starten und Auswahl **2**
verwenden. Der Updateassistent kommt aus dem gewählten Anlagenrelease.

```bash
/opt/schrankeninstaller/install.sh
```

Auf einem vorhandenen Pi einmal die direkten Terminalbefehle einrichten.
Dieser Schritt installiert das Befehlswerkzeug; die Terminalsoftware läuft weiter.

```bash
/opt/schrankeninstaller/install.sh --install-command
```

```bash
sudo schrankenanlage --prepare-update
```

```bash
sudo schrankenanlage --apply-update
```

### Servicebereich der Kasse

Ab Version 1.4.0 kann der installierte Systemhelfer Terminalupdates ohne interaktive Eingabe vorbereiten und aktivieren. Die Aktion benötigt ein ausdrücklich bestätigtes Anlagenrelease, einen eingerichteten root-privaten GitHub-Zugang und einen per HTTPS geprüften Serverstand, der dem Manifest entspricht. Die Bestätigung erfolgt in der Kassen-GUI. Der Terminaldienst wird bei der Vorbereitung nicht gestoppt.

## Geplantes Terminalupdate ab Installer 1.5.0

Bei einem Terminal ab 3.24.0 mit entsprechendem Servicehelfer kann ein bereits vollständig vorbereitetes Paket als eigener Update-Modus vorgemerkt werden. Der Schrankendienst läuft bis zum sicheren Betriebsfenster normal weiter.

```bash
sudo schrankenanlage --prepare-update
```

```bash
sudo schrankenanlage --schedule-update
```

Ein optionales `--target vX.Y.Z` muss zum vorbereiteten Anlagenrelease passen. Die Statusabfrage zeigt den vom root-geschützten Helfer ausgeführten Auftrag.

```bash
schrankenanlage --update-status
```

Der Installer erlaubt bestätigte, zielgebundene root-Aufträge aus dem Servicehelfer ohne interaktives Terminal. Für andere direkte Updateaufrufe bleibt die interaktive Bestätigung bestehen.
