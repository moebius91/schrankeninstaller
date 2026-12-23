"""Geführter Einstieg in die private Schrankenzentrale-Auslieferung."""

import argparse
import base64
import fcntl
import getpass
import json
import os
from pathlib import Path
import pwd
import grp
import re
import ssl
import stat
import subprocess
import sys
import tempfile
import warnings
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPSHandler, HTTPRedirectHandler


REPOSITORY = "moebius91/schrankenzentrale"
PUBLIC_URL = "https://github.com/moebius91/schrankeninstaller.git"
PUBLIC_HOME = Path("/opt/schrankeninstaller")
TERMINAL_REPOSITORY = "moebius91/schrankeneinausfahrt"
TOKEN_FILE = Path("/etc/schrankenanlage/github-token")
RELEASE_TAG = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
TOKEN = re.compile(r"[a-zA-Z0-9_]+")
COMPONENTS = ("server", "gui", "alpr", "pi-image")
TERMINAL_DIR = Path("/opt/schrankeneinausfahrt")
TERMINAL_CONFIG = Path("/etc/schrankeneinausfahrt/env")
PREPARED_TERMINAL = Path("/var/lib/schrankeninstaller/terminal-update.json")
TERMINAL_ACTIONS = {"--update": "1", "--prepare-update": "2", "--apply-update": "3", "--rollback": "4"}
TERMINAL_BRIDGE = "# Managed by Schrankeninstaller (terminal command)"


def public_versions(git):
    tags = {}
    for line in git("ls-remote", "--tags", "--refs", PUBLIC_URL).splitlines():
        sha, ref = line.split()
        match = RELEASE_TAG.fullmatch(ref.removeprefix("refs/tags/"))
        if match:
            tags[tuple(map(int, match.groups()))] = sha, ref
    return tags


def refresh_public_installer(root):
    if not (root / ".git").is_dir():
        return False
    owner = root.stat().st_uid
    prefix = []
    if owner != os.geteuid():
        if os.geteuid() != 0 or os.environ.get("SUDO_UID") != str(owner):
            return False
        prefix = ["runuser", "-u", pwd.getpwuid(owner).pw_name, "--"]
    command = [*prefix, "git", "-c", "core.hooksPath=/dev/null", "-c", "credential.helper=", "-C", str(root)]

    def git(*args):
        return subprocess.run([*command, *args], check=True, text=True, capture_output=True, timeout=60,
                              env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}).stdout.strip()

    try:
        if git("remote", "get-url", "origin") != PUBLIC_URL:
            return False
        if git("status", "--porcelain"):
            print("Installer-Checkout enthält lokale Änderungen. Der abgelegte Stand wird verwendet.", flush=True)
            return False
        current = (root / "VERSION").read_text().strip()
        print(f"Installer {current}: Prüfe veröffentlichte Versionen auf GitHub.", flush=True)
        tags = public_versions(git)
        if not tags or max(tags) <= tuple(map(int, current.split("."))):
            return False
        expected, ref = tags[max(tags)]
        git("fetch", "--no-tags", PUBLIC_URL, ref)
        if git("rev-parse", "FETCH_HEAD") != expected or git("cat-file", "-t", "FETCH_HEAD") != "tag":
            raise ValueError("Installer-Tag konnte nicht bestätigt werden.")
        commit = git("rev-parse", "FETCH_HEAD^{commit}")
        version = ref.removeprefix("refs/tags/v")
        if git("show", f"{commit}:VERSION") != version:
            raise ValueError("Installer-Version und GitHub-Tag stimmen nicht überein.")
        git("merge-base", "--is-ancestor", "HEAD", commit)
        git("checkout", "--detach", "--quiet", commit)
        print(f"Installer {version} ist aktualisiert. Der Aufruf wird fortgesetzt.", flush=True)
        return True
    except (OSError, ValueError, subprocess.SubprocessError):
        print("Installer-Aktualisierung konnte nicht abgeschlossen werden. Der abgelegte Stand wird verwendet.", flush=True)
        return False


def stored_token(path):
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    except OSError as error:
        raise ValueError(f"GitHub-Token-Datei kann nicht sicher geöffnet werden: {path}") from error
    with os.fdopen(descriptor, encoding="utf-8") as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o077:
            raise ValueError(f"{path} muss eine reguläre Datei von root mit Modus 0600 sein.")
        token = source.read().strip()
    if not TOKEN.fullmatch(token):
        raise ValueError(f"Der GitHub-Token in {path} ist ungültig.")
    return token


def request_token(repository=REPOSITORY):
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            token = getpass.getpass(f"GitHub-Token mit Lesezugriff auf {repository}: ").strip()
        except getpass.GetPassWarning as error:
            raise ValueError("Für die verdeckte Token-Eingabe ein interaktives Terminal öffnen.") from error
    if not TOKEN.fullmatch(token):
        raise ValueError("Kein gültiger GitHub-Token eingegeben.")
    return token


def save_token(path, token, previous_token=None):
    path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as staged:
        staged_path = Path(staged.name)
        try:
            staged.write(token + "\n")
            staged.flush()
            try:
                os.link(staged_path, path)
            except FileExistsError:
                current = stored_token(path)
                if current != token:
                    if previous_token is None or current != previous_token:
                        raise ValueError(f"{path} wurde inzwischen angelegt. Installer erneut starten.")
                    staged_path.replace(path)
        finally:
            staged_path.unlink(missing_ok=True)


def api_json(endpoint, token, repository=REPOSITORY):
    headers = f'header = "Authorization: Bearer {token}"\nheader = "Accept: application/vnd.github+json"\n'
    result = subprocess.run(
        ["curl", "--disable", "--config", "-", "--fail", "--silent", "--show-error",
         "--proto", "=https", "--connect-timeout", "20", "--max-time", "60",
         f"https://api.github.com/repos/{repository}" + endpoint],
        input=headers, text=True, capture_output=True,
    )
    if result.returncode:
        raise ValueError(f"GitHub-Abruf fehlgeschlagen: {result.stderr.strip()}\n"
                         f"Token und Lesezugriff auf {repository} prüfen.")
    return json.loads(result.stdout)


def stable(release):
    return (not release["draft"] and not release["prerelease"]
            and RELEASE_TAG.fullmatch(release["tag_name"]))


def menu_input(prompt, default):
    answer = input(f"{prompt} [{default}, q zum Abbrechen]: ").strip()
    if answer.lower() == "q":
        print("Installer beendet.")
        raise SystemExit(0)
    return answer or default


def published_release_tags(token):
    latest = api_json("/releases/latest", token)
    if not stable(latest):
        raise ValueError("GitHub meldet kein stabiles Anlagenrelease als neuesten Stand.")
    recent = api_json("/releases?per_page=20", token)
    available = {latest["tag_name"]} | {item["tag_name"] for item in recent if stable(item)}
    return sorted(available, key=lambda tag: tuple(map(int, tag[1:].split("."))), reverse=True)


def select_release(token):
    tags = published_release_tags(token)
    print("Verfügbare Anlagenversionen: " + ", ".join(tags[:5]), flush=True)
    tag = menu_input("Gewünschte Anlagenversion", tags[0])
    if not RELEASE_TAG.fullmatch(tag):
        raise ValueError("Die Anlagenversion im Format vX.Y.Z angeben.")
    if tag not in tags:
        selected = api_json(f"/releases/tags/{tag}", token)
        if not stable(selected) or selected["tag_name"] != tag:
            raise ValueError(f"{tag} ist kein veröffentlichtes stabiles Anlagenrelease.")
    return tag


def tagged_commit(tag, token, repository=REPOSITORY, expected_commit=None):
    def api(endpoint):
        if repository == REPOSITORY:
            return api_json(endpoint, token)
        return api_json(endpoint, token, repository)

    reference = api(f"/git/ref/tags/{tag}")["object"]
    if reference["type"] != "tag" or not re.fullmatch(r"[a-f0-9]{40}", reference["sha"]):
        raise ValueError(f"Der Anlagen-Tag {tag} ist kein annotierter Tag.")
    tagged = api(f"/git/tags/{reference['sha']}")
    if tagged["tag"] != tag or tagged["object"]["type"] != "commit":
        raise ValueError(f"Der Anlagen-Tag {tag} verweist nicht direkt auf einen Commit.")
    commit = tagged["object"]["sha"]
    if not re.fullmatch(r"[a-f0-9]{40}", commit) or (expected_commit is not None and commit != expected_commit):
        raise ValueError(f"Quell-Tag {tag} stimmt nicht mit der veröffentlichten Anlagenfreigabe überein.")
    return commit


def checkout_tag(tag, token, checkout, repository=REPOSITORY, expected_commit=None):
    commit = tagged_commit(tag, token, repository, expected_commit)
    url = f"https://github.com/{repository}.git"
    auth = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    environment = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "SCHRANKEN_GIT_AUTH": f"Authorization: Basic {auth}"}
    subprocess.run(
        ["git", "-c", "credential.helper=", "-c", "advice.detachedHead=false",
         f"--config-env=http.{url}.extraHeader=SCHRANKEN_GIT_AUTH",
         "clone", "--quiet", "--single-branch", "--branch", tag, url, checkout],
        env=environment, check=True,
    )
    head = subprocess.check_output(["git", "-C", checkout, "rev-parse", "HEAD"], text=True).strip()
    if head != commit:
        raise ValueError(f"Der ausgecheckte Commit stimmt nicht mit dem Anlagen-Tag {tag} überein.")
    return commit


def checkout_release(tag, token, checkout):
    checkout_tag(tag, token, checkout)
    manifest = json.loads((checkout / "release.json").read_text())
    if manifest["release"] != tag:
        raise ValueError(f"Das Anlagenmanifest stimmt nicht mit dem Tag {tag} überein.")
    return manifest["versions"]


def select_components():
    print("Komponenten auswählen (mehrere Nummern mit Leerzeichen trennen):")
    for label in ("1  Schrankenserver", "2  Kassen-GUI", "3  ALPR (Kennzeichenerkennung)",
                  "4  Pi-SD-Karten-Image (mit GUI)"):
        print(label)
    answer = menu_input("Auswahl", "1 2 3 4")
    numbers = answer.replace(",", " ").split()
    if not numbers or set(numbers) - {"1", "2", "3", "4"} or len(numbers) != len(set(numbers)):
        raise ValueError("Bitte die gewünschten Komponentennummern einmal angeben.")
    selected = tuple(name for index, name in enumerate(COMPONENTS, 1) if str(index) in numbers)
    if "pi-image" in selected and "gui" not in selected:
        raise ValueError("Das Pi-SD-Karten-Image benötigt die Kassen-GUI zum Schreiben. Bitte GUI mit auswählen.")
    return selected


def confirm(message):
    return input(f"{message}? [j/N]: ").strip().lower() in ("j", "ja")


def describe_components(components, versions):
    labels = {"server": f"Schrankenserver {versions['schrankenserver']}",
              "gui": f"Kassen-GUI {versions['schrankengui']}",
              "alpr": "ALPR", "pi-image": f"Pi-SD-Karten-Image {versions['schrankeneinausfahrt']}"}
    return ", ".join(labels[name] for name in components)


def install():
    if os.geteuid() != 0:
        raise ValueError("Den Installer über install.sh starten, damit sudo geöffnet wird.")
    if Path("/opt/schrankenanlage/release.json").exists():
        print("Auf dem Rechner ist bereits ein Anlagenrelease installiert.", flush=True)
        print("2  Nur Updateassistent aktualisieren", flush=True)
        choice = menu_input("Auswahl", "2")
        if choice != "2":
            raise ValueError("Für Anlagenupdates den vorhandenen Updateassistenten verwenden.")
    else:
        print("1  Komplette Kasse einrichten: Server, GUI, ALPR und Pi-SD-Karten-Image", flush=True)
        print("2  Nur Updateassistent einrichten", flush=True)
        print("3  Komponenten frei auswählen", flush=True)
        choice = menu_input("Auswahl", "1")
        if choice not in ("1", "2", "3"):
            raise ValueError("Bitte 1, 2 oder 3 wählen.")

    components = select_components() if choice == "3" else COMPONENTS

    token = stored_token(TOKEN_FILE) or request_token()
    tag = select_release(token)
    with tempfile.TemporaryDirectory(prefix="schrankeninstaller-") as work:
        checkout = Path(work) / "release"
        versions = checkout_release(tag, token, checkout)
        arguments = []
        if choice in ("1", "3"):
            action = f"{describe_components(components, versions)} installieren"
            entry = checkout / "install.sh"
            if components != COMPONENTS:
                if not (checkout / "runtime/component_selection.py").is_file():
                    raise ValueError(f"{tag} unterstützt noch keine freie Komponentenauswahl. "
                                     "Ein Anlagenrelease mit Setup ab 1.16.0 auswählen.")
                arguments = ["--components", ",".join(components)]
        else:
            action = f"Nur Updateassistent aus Setup {versions['setup']} installieren"
            entry = checkout / "runtime/install-version-command.sh"
        if not entry.is_file():
            raise ValueError(f"{tag} unterstützt diese Auswahl nicht. Ein neueres Anlagenrelease wählen.")
        if not confirm(action):
            print("Installation abgebrochen.")
            return
        save_token(TOKEN_FILE, token)
        subprocess.run(["bash", entry, *arguments], cwd=checkout, check=True)
        print("Installation abgeschlossen.")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Der Schrankenserver darf nicht auf einen anderen Endpunkt umleiten.")


def verify_terminal_server(url, certificate, expected, *, service_confirmed=False):
    print(f"Dieses Anlagenrelease setzt die freigegebene Kombination mit Server {expected} voraus.")
    if not service_confirmed:
        actual = input("Installierte Serverversion (auf dem Server schrankenanlage --version): ").strip()
        if actual != expected:
            raise ValueError(f"Server {actual} ist für dieses Ziel nicht freigegeben. Benötigt wird Server {expected}. "
                             "Eine zum Server passende Anlagenversion wählen oder den Server zuerst aktualisieren.")
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment
            or any(ord(char) <= 32 for char in url)):
        raise ValueError("Bitte die HTTPS-Basisadresse des Schrankenservers ohne Zugangsdaten angeben.")
    context = ssl.create_default_context(cafile=str(certificate))
    with build_opener(HTTPSHandler(context=context), NoRedirect()).open(
            url.rstrip("/") + "/api/health", timeout=10) as response:
        if (response.status != 200 or response.read(16).strip() != b"OK"
                or response.headers.get("X-Schranken-Api-Version", "").split(".")[0] != "2"):
            raise ValueError("Der Schrankenserver ist nicht betriebsbereit oder meldet keine API V2.")
        if service_confirmed and response.headers.get("X-Schranken-Server-Version") != expected:
            raise ValueError(f"Die freigegebene Serverversion {expected} wurde am erreichbaren Server nicht bestätigt.")
    print("Serververbindung mit TLS und API V2 geprüft.")


def installed_terminal_version():
    source = TERMINAL_DIR / "schranken_terminal/__init__.py"
    if not source.is_file():
        return None
    match = re.search(r'^__version__ = "(\d+\.\d+\.\d+)"$', source.read_text(), re.M)
    if not match:
        raise ValueError("Die installierte Terminalversion ist nicht lesbar.")
    return match[1]


def check_terminal_update():
    current = installed_terminal_version()
    if not current:
        raise ValueError("Keine installierte Terminalsoftware erkannt.")
    print(f"Terminal installiert: {current}. Veröffentlichten Stand prüfen.", flush=True)
    token = stored_token(TOKEN_FILE)
    if not token:
        raise ValueError(f"GitHub-Token fehlt unter {TOKEN_FILE}. Den Installer einmal einrichten.")
    tag = published_release_tags(token)[0]
    commit = tagged_commit(tag, token)
    contents = api_json(f"/contents/release.json?ref={commit}", token)
    if contents["encoding"] != "base64":
        raise ValueError(f"Anlagenmanifest für {tag} nicht lesbar.")
    manifest = json.loads(base64.b64decode(contents["content"]))
    target = manifest["versions"]["schrankeneinausfahrt"]
    terminal_tag = manifest["tags"]["schrankeneinausfahrt"]
    terminal_commit = manifest["commits"]["schrankeneinausfahrt"]
    if (manifest["release"] != tag or terminal_tag != f"v{target}" or
            not RELEASE_TAG.fullmatch(terminal_tag) or not re.fullmatch(r"[a-f0-9]{40}", terminal_commit)):
        raise ValueError("Das Anlagenmanifest enthält keinen eindeutigen Terminalstand.")
    actual_version = tuple(map(int, current.split(".")))
    target_version = tuple(map(int, target.split(".")))
    required_server = manifest["versions"]["schrankenserver"]
    if manifest["api_major"] != 2:
        result = "Andere API-Hauptversion; Update gesperrt"
    elif actual_version < target_version:
        result = f"Update verfügbar; freigegebener Server {required_server} erforderlich"
    elif actual_version == target_version:
        result = "Aktuell"
    else:
        result = "Installierter Stand ist neuer"
    print(f"Neueste Anlagenfreigabe: {tag}")
    print(f"Terminal: installiert {current} | verfügbar {target} | {result}")
    installer_version = (Path(__file__).resolve().parent / "VERSION").read_text().strip()
    tags = public_versions(lambda *args: subprocess.check_output(
        ["git", "-c", "credential.helper=", *args], text=True, timeout=60,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}))
    if tags:
        newest = max(tags)
        installed = tuple(map(int, installer_version.split(".")))
        result = ("Update verfügbar" if installed < newest else
                  "Aktuell" if installed == newest else "Installierter Stand ist neuer")
        print(f"Installer: installiert {installer_version} | verfügbar {'.'.join(map(str, newest))} | {result}")
    else:
        print(f"Installer: installiert {installer_version} | veröffentlichter Stand nicht ermittelbar")


def existing_terminal_server():
    info = TERMINAL_CONFIG.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
        raise ValueError("Die Terminalkonfiguration ist nicht als geschützte Root-Datei eingerichtet.")
    values = subprocess.check_output(
        ["bash", "-ec", 'source "$1"; printf "%s\\0%s\\0" "$SCHRANKEN_BASE_URL" "$SCHRANKEN_CA_CERT"',
         "bash", TERMINAL_CONFIG]).decode().split("\0")
    certificate = Path(values[1])
    if not certificate.is_absolute():
        certificate = TERMINAL_DIR / certificate
    return values[0], certificate


def checkout_terminal(manifest, token, package):
    if manifest["api_major"] != 2:
        raise ValueError("Der Terminalinstaller benötigt ein V2-Anlagenrelease.")
    version = manifest["versions"]["schrankeneinausfahrt"]
    tag = manifest["tags"]["schrankeneinausfahrt"]
    commit = manifest["commits"]["schrankeneinausfahrt"]
    if tag != f"v{version}" or not RELEASE_TAG.fullmatch(tag):
        raise ValueError("Das Anlagenrelease enthält keinen stabilen Terminal-Tag.")
    checkout_tag(tag, token, package, TERMINAL_REPOSITORY, commit)
    marker = {"version": version, "source_commit": commit}
    (package / "build-info.json").write_text(json.dumps(marker) + "\n")
    return package / "install/install.sh"


def terminal_identity(package):
    url = input("HTTPS-Adresse des Schrankenservers: ").strip().rstrip("/")
    certificate = Path(input("Pfad zum öffentlichen CA-Zertifikat: ").strip()).expanduser()
    device_id = input("Geräte-ID (z. B. entry-1): ").strip()
    site_id = input("Standort-ID [site-1]: ").strip() or "site-1"
    mode = input("Terminalrolle [Einfahrt/Ausfahrt]: ").strip().lower()
    modes = {"einfahrt": "entry", "ausfahrt": "exit", "entry": "entry", "exit": "exit"}
    if mode not in modes or not all(re.fullmatch(r"[a-zA-Z0-9_.-]+", value) for value in (device_id, site_id)):
        raise ValueError("Eine eindeutige Geräte-ID, Standort-ID und Einfahrt oder Ausfahrt angeben.")
    credential = getpass.getpass("Gerätezugang des Servers (dev_…): ").strip()
    if not re.fullmatch(r"dev_[^\s<>]+", credential):
        raise ValueError("Ein gültiger Gerätezugang des Schrankenservers ist erforderlich.")
    profile = input("Pfad zum Hardwareprofil [veröffentlichtes Basisprofil]: ").strip()
    profile = Path(profile).expanduser() if profile else package / "deploy/pi-gen/profiles/base/hardware_profile.json"
    if not profile.is_file():
        raise ValueError(f"Hardwareprofil nicht gefunden: {profile}")
    subprocess.run([sys.executable, "-B", "-c",
                    "from schranken_terminal.hardware_profile import load_runtime_hardware_settings; "
                    "import sys; load_runtime_hardware_settings(sys.argv[1], {})",
                    str(profile.resolve())], cwd=package, check=True)
    return url, certificate, device_id, site_id, modes[mode], credential, profile


def provision_terminal(identity):
    url, certificate, device, site, mode, credential, profile = identity
    config_dir = TERMINAL_CONFIG.parent
    ca_target = config_dir / "ca.pem"
    profile_target = config_dir / "hardware_profile.json"
    for source, target in ((certificate, ca_target), (profile, profile_target)):
        if source.resolve() != target.resolve():
            subprocess.run(["install", "-m", "0644", source, target], check=True)
    values = "\n".join((url, credential, str(ca_target), device, site, mode)) + "\n"
    subprocess.run(["bash", TERMINAL_DIR / "install/provision_device.sh"],
                   input=values, text=True, check=True)


def terminal_service_environment():
    username = os.environ.get("SUDO_USER") or "pi"
    try:
        user = pwd.getpwnam(username)
    except KeyError:
        username = input("Vorhandener Raspberry-Pi-Benutzer für den Terminaldienst: ").strip()
        user = pwd.getpwnam(username)
    if user.pw_uid == 0:
        raise ValueError("Der Terminaldienst benötigt einen eigenen unprivilegierten Benutzer.")
    return {**os.environ, "SERVICE_USER": username, "SERVICE_GROUP": grp.getgrgid(user.pw_gid).gr_name}


def terminal_token(*, service_confirmed=False):
    repositories = f"{REPOSITORY} und {TERMINAL_REPOSITORY}"
    previous = stored_token(TOKEN_FILE)
    if previous:
        try:
            api_json("", previous, TERMINAL_REPOSITORY)
            return previous, None
        except ValueError:
            print("Der bisherige Token erlaubt keinen Abruf des Terminalrepositorys. "
                  "Bitte einen neuen Token mit Zugriff auf beide Repositorys eingeben.")
    if service_confirmed:
        raise ValueError(f"GitHub-Token mit Zugriff auf {repositories} unter {TOKEN_FILE} erforderlich.")
    token = request_token(repositories)
    api_json("", token, TERMINAL_REPOSITORY)
    api_json("", token)
    return token, previous


def write_terminal_preparation(manifest):
    PREPARED_TERMINAL.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=PREPARED_TERMINAL.parent, delete=False) as file:
        staged = Path(file.name)
        try:
            json.dump(manifest, file)
            file.flush()
            os.fsync(file.fileno())
            staged.replace(PREPARED_TERMINAL)
        finally:
            staged.unlink(missing_ok=True)


def install_terminal_command():
    source = PUBLIC_HOME / "terminal-command.sh"
    if not source.is_file() or any(path.is_symlink() or path.stat().st_uid != 0 or path.stat().st_mode & 0o022
                                   for path in (PUBLIC_HOME, source, PUBLIC_HOME / "install.sh")):
        raise ValueError("Den Installer unter /opt/schrankeninstaller als root ablegen.")
    if not (TERMINAL_DIR / "schrankenanlage").is_file():
        raise ValueError("Für den Befehl muss bereits ein Terminal installiert sein.")
    target = Path("/usr/local/bin/schrankenanlage")
    if not target.is_file() or target.is_symlink() or target.stat().st_uid != 0 or target.stat().st_mode & 0o022:
        raise ValueError("Die root-eigene Versionsabfrage des Terminalpakets fehlt.")
    if target.read_bytes() == source.read_bytes():
        return
    if TERMINAL_BRIDGE not in target.read_text():
        subprocess.run(["install", "-D", "-m", "0755", target,
                        "/usr/local/lib/schrankeninstaller/terminal-version"], check=True)
    with tempfile.TemporaryDirectory(prefix=".schrankeninstaller-", dir=target.parent) as work:
        command = Path(work) / "schrankenanlage"
        subprocess.run(["install", "-m", "0755", source, command], check=True)
        command.replace(target)
    print("Terminal-Updatebefehle sind verfügbar.", flush=True)


def terminal_installer(action=None, target=None, *, service_confirmed=False):
    PREPARED_TERMINAL.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (PREPARED_TERMINAL.parent / "terminal.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run_terminal_menu(action, target, service_confirmed=service_confirmed)


def run_terminal_menu(action=None, requested_target=None, *, service_confirmed=False):
    current = installed_terminal_version()
    if action and not current:
        raise ValueError("Der Updatebefehl erfordert ein vorhandenes Terminal. Erst den Installer ohne Optionen starten.")
    if current and not action:
        print(f"Installiertes Terminal: {current}")
        print("1  Terminal aktualisieren (vorbereiten und bestätigen)")
        print("2  Update bei laufendem Terminal vorbereiten")
        print("3  Vorbereitetes Update aktivieren")
        print("4  Vorherigen Stand wiederherstellen")
        print("5  Terminal provisionieren")
    elif not current:
        print("1  Raspberry-Pi-Terminal erstmalig installieren")
    choice = action or menu_input("Auswahl", "1")
    if choice not in (("1", "2", "3", "4", "5") if current else ("1",)):
        raise ValueError("Bitte einen angebotenen Terminal-Installationsweg auswählen.")
    if choice == "4":
        if confirm("Vorherigen Terminalstand im Wartungsfenster wiederherstellen"):
            subprocess.run(["bash", TERMINAL_DIR / "install/install.sh", "--rollback"], check=True)
            if (PUBLIC_HOME / "terminal-command.sh").is_file():
                install_terminal_command()
        return

    token, previous_token = terminal_token(service_confirmed=service_confirmed)
    if choice == "3":
        if not PREPARED_TERMINAL.is_file():
            raise ValueError("Kein vorbereitetes Paket vorhanden. Zuerst Auswahl 2 ausführen.")
        previous = json.loads(PREPARED_TERMINAL.read_text())
        tag = previous["release"]
        if requested_target is not None and requested_target != tag:
            raise ValueError(f"Vorbereitet ist {tag}. Das gewünschte Ziel zuerst vorbereiten.")
    elif requested_target:
        delivery = api_json(f"/releases/tags/{requested_target}", token)
        if delivery["draft"] or delivery["prerelease"] or delivery["tag_name"] != requested_target:
            raise ValueError(f"{requested_target} ist kein veröffentlichtes stabiles Anlagenrelease.")
        tag = requested_target
    else:
        tag = select_release(token)
    with tempfile.TemporaryDirectory(prefix="schrankeninstaller-pi-") as work:
        checkout = Path(work) / "release"
        checkout_release(tag, token, checkout)
        manifest = json.loads((checkout / "release.json").read_text())
        target = manifest["versions"]["schrankeneinausfahrt"]
        if choice == "3" and manifest != previous:
            raise ValueError("Der vorbereitete Anlagenstand hat sich geändert. Update erneut vorbereiten.")
        if current and choice != "5" and tuple(map(int, target.split("."))) <= tuple(map(int, current.split("."))):
            raise ValueError(f"Terminal {current} ist bereits installiert oder neuer als {target}. "
                             "Für den geprüften Rückweg Auswahl 4 verwenden.")
        if current and choice == "5" and current != target:
            raise ValueError("Zur Provisionierung das Anlagenrelease der installierten Terminalversion wählen.")
        print(f"Anlagenrelease {tag}: Terminal {target}, kompatibler Server {manifest['versions']['schrankenserver']}.")
        package = Path(work) / "terminal"
        entry = checkout_terminal(manifest, token, package)
        identity = terminal_identity(package) if not current or choice == "5" else None
        url, certificate = identity[:2] if identity else existing_terminal_server()
        verify_terminal_server(url, certificate, manifest["versions"]["schrankenserver"], service_confirmed=service_confirmed)
        if choice == "5":
            if confirm("Geräteprovisionierung übernehmen und Terminaldienst starten"):
                save_token(TOKEN_FILE, token, previous_token)
                provision_terminal(identity)
            return
        if not current:
            if not confirm(f"Terminal {target} installieren und provisionieren"):
                return
            save_token(TOKEN_FILE, token, previous_token)
            subprocess.run(["bash", entry], cwd=package, env=terminal_service_environment(), check=True)
            provision_terminal(identity)
            if (PUBLIC_HOME / "terminal-command.sh").is_file():
                install_terminal_command()
            return
        if choice in ("1", "2"):
            if not service_confirmed and not confirm(f"Terminalupdate {current} → {target} bei laufendem Dienst vorbereiten"):
                return
            save_token(TOKEN_FILE, token, previous_token)
            subprocess.run(["bash", entry, "--prepare"], cwd=package, check=True)
            write_terminal_preparation(manifest)
            if choice == "2":
                print("Vorbereitung abgeschlossen. Zur späteren Aktivierung Installer erneut starten und Auswahl 3 wählen.")
                return
        if service_confirmed or confirm(f"Terminal {target} im Wartungsfenster aktivieren"):
            save_token(TOKEN_FILE, token, previous_token)
            subprocess.run(["bash", entry, "--apply-prepared"], cwd=package, check=True)
            PREPARED_TERMINAL.unlink(missing_ok=True)
            if (PUBLIC_HOME / "terminal-command.sh").is_file():
                install_terminal_command()


def main(platform, arguments):
    parser = argparse.ArgumentParser(description="Geführter Schrankeninstaller")
    actions = parser.add_mutually_exclusive_group()
    for flag, choice in TERMINAL_ACTIONS.items():
        actions.add_argument(flag, dest="action", action="store_const", const=choice)
    actions.add_argument("--install-command", action="store_true")
    actions.add_argument("--check-update", action="store_true")
    parser.add_argument("--target")
    parser.add_argument("--service-confirmed", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(arguments)
    if args.service_confirmed and (platform != "terminal" or args.action not in ("2", "3") or not args.target):
        parser.error("--service-confirmed benötigt ein ausdrückliches Terminal-Updateziel.")
    if args.target and (args.action not in ("1", "2", "3") or not RELEASE_TAG.fullmatch(args.target)):
        parser.error("--target erwartet einen Anlagen-Tag vX.Y.Z bei Vorbereitung oder Aktivierung.")
    if platform != "terminal" and (args.install_command or args.action not in (None, "4")):
        parser.error("Auf Debian die Updateoptionen über schrankenanlage aufrufen.")
    if args.check_update:
        if platform == "terminal":
            check_terminal_update()
        else:
            subprocess.run(["/usr/local/bin/schrankenanlage", "--check-update"], check=True)
        return
    installer_root = Path(__file__).resolve().parent
    if refresh_public_installer(installer_root):
        executable = installer_root / "install.sh"
        os.execv(executable, [str(executable), *arguments])
    if platform == "terminal":
        if args.install_command:
            install_terminal_command()
        else:
            if installed_terminal_version() and (PUBLIC_HOME / "terminal-command.sh").is_file():
                install_terminal_command()
            terminal_installer(args.action, args.target, service_confirmed=args.service_confirmed)
    elif args.action == "4":
        subprocess.run(["/usr/local/bin/schrankenanlage", "--rollback"], check=True)
    else:
        install()


if __name__ == "__main__":
    try:
        main(sys.argv[1] if len(sys.argv) > 1 else "kasse", sys.argv[2:])
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("\nInstallation abgebrochen.") from None
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(str(error)) from None
    except subprocess.CalledProcessError:
        raise SystemExit("Ein Installationsschritt ist fehlgeschlagen. Die Meldung darüber nennt den Schritt.") from None
