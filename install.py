"""Geführter Einstieg in die private Schrankenzentrale-Auslieferung."""

import base64
import getpass
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import warnings


REPOSITORY = "moebius91/schrankenzentrale"
GIT_URL = f"https://github.com/{REPOSITORY}.git"
API = f"https://api.github.com/repos/{REPOSITORY}"
TOKEN_FILE = Path("/etc/schrankenanlage/github-token")
RELEASE_TAG = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
TOKEN = re.compile(r"[a-zA-Z0-9_]+")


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


def request_token():
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            token = getpass.getpass(f"GitHub-Token mit Lesezugriff auf {REPOSITORY}: ").strip()
        except getpass.GetPassWarning as error:
            raise ValueError("Für die verdeckte Token-Eingabe ein interaktives Terminal öffnen.") from error
    if not TOKEN.fullmatch(token):
        raise ValueError("Kein gültiger GitHub-Token eingegeben.")
    return token


def save_token(path, token):
    path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent) as staged:
        staged.write(token + "\n")
        staged.flush()
        try:
            os.link(staged.name, path)
        except FileExistsError:
            if stored_token(path) != token:
                raise ValueError(f"{path} wurde inzwischen angelegt. Installer erneut starten.")


def api_json(endpoint, token):
    headers = f'header = "Authorization: Bearer {token}"\nheader = "Accept: application/vnd.github+json"\n'
    result = subprocess.run(
        ["curl", "--disable", "--config", "-", "--fail", "--silent", "--show-error",
         "--proto", "=https", "--connect-timeout", "20", "--max-time", "60", API + endpoint],
        input=headers, text=True, capture_output=True,
    )
    if result.returncode:
        raise ValueError(f"GitHub-Abruf fehlgeschlagen: {result.stderr.strip()}\n"
                         f"Token und Lesezugriff auf {REPOSITORY} prüfen.")
    return json.loads(result.stdout)


def stable(release):
    return (not release["draft"] and not release["prerelease"]
            and RELEASE_TAG.fullmatch(release["tag_name"]))


def select_release(token):
    latest = api_json("/releases/latest", token)
    if not stable(latest):
        raise ValueError("GitHub meldet kein stabiles Anlagenrelease als neuesten Stand.")
    recent = api_json("/releases?per_page=20", token)
    available = {latest["tag_name"]} | {item["tag_name"] for item in recent if stable(item)}
    tags = sorted(available, key=lambda tag: tuple(map(int, tag[1:].split("."))), reverse=True)
    print("Verfügbare Anlagenversionen: " + ", ".join(tags[:5]), flush=True)
    tag = input(f"Gewünschte Anlagenversion [{tags[0]}]: ").strip() or tags[0]
    if not RELEASE_TAG.fullmatch(tag):
        raise ValueError("Die Anlagenversion im Format vX.Y.Z angeben.")
    if tag not in tags:
        selected = api_json(f"/releases/tags/{tag}", token)
        if not stable(selected) or selected["tag_name"] != tag:
            raise ValueError(f"{tag} ist kein veröffentlichtes stabiles Anlagenrelease.")
    return tag


def checkout_release(tag, token, checkout):
    reference = api_json(f"/git/ref/tags/{tag}", token)["object"]
    if reference["type"] != "tag" or not re.fullmatch(r"[a-f0-9]{40}", reference["sha"]):
        raise ValueError(f"Der Anlagen-Tag {tag} ist kein annotierter Tag.")
    tagged = api_json(f"/git/tags/{reference['sha']}", token)
    if tagged["tag"] != tag or tagged["object"]["type"] != "commit":
        raise ValueError(f"Der Anlagen-Tag {tag} verweist nicht direkt auf einen Commit.")
    auth = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    environment = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "SCHRANKEN_GIT_AUTH": f"Authorization: Basic {auth}"}
    subprocess.run(
        ["git", "-c", "credential.helper=", "-c", "advice.detachedHead=false",
         f"--config-env=http.{GIT_URL}.extraHeader=SCHRANKEN_GIT_AUTH",
         "clone", "--quiet", "--single-branch", "--branch", tag, GIT_URL, checkout],
        env=environment, check=True,
    )
    head = subprocess.check_output(["git", "-C", checkout, "rev-parse", "HEAD"], text=True).strip()
    if head != tagged["object"]["sha"]:
        raise ValueError(f"Der ausgecheckte Commit stimmt nicht mit dem Anlagen-Tag {tag} überein.")
    manifest = json.loads((checkout / "release.json").read_text())
    if manifest["release"] != tag:
        raise ValueError(f"Das Anlagenmanifest stimmt nicht mit dem Tag {tag} überein.")
    return manifest["versions"]


def install():
    if os.geteuid() != 0:
        raise ValueError("Den Installer über install.sh starten, damit sudo geöffnet wird.")
    if Path("/opt/schrankenanlage/release.json").exists():
        print("Auf dem Rechner ist bereits ein Anlagenrelease installiert.", flush=True)
        print("2  Nur Updateassistent aktualisieren", flush=True)
        choice = input("Auswahl [2]: ").strip() or "2"
        if choice != "2":
            raise ValueError("Für Anlagenupdates den vorhandenen Updateassistenten verwenden.")
    else:
        print("1  Kasse einrichten: Server, GUI, ALPR und Pi-SD-Karten-Image", flush=True)
        print("2  Nur Updateassistent einrichten", flush=True)
        choice = input("Auswahl [1]: ").strip() or "1"
        if choice not in ("1", "2"):
            raise ValueError("Bitte 1 für die Kasse oder 2 für den Updateassistenten wählen.")

    token = stored_token(TOKEN_FILE) or request_token()
    tag = select_release(token)
    with tempfile.TemporaryDirectory(prefix="schrankeninstaller-") as work:
        checkout = Path(work) / "release"
        versions = checkout_release(tag, token, checkout)
        if choice == "1":
            action = (f"Kasse mit Server {versions['schrankenserver']}, GUI {versions['schrankengui']}, "
                      f"ALPR und Kartenimage {versions['schrankeneinausfahrt']} installieren")
            entry = checkout / "install.sh"
        else:
            action = f"Nur Updateassistent aus Setup {versions['setup']} installieren"
            entry = checkout / "runtime/install-version-command.sh"
        if not entry.is_file():
            raise ValueError(f"{tag} unterstützt diese Auswahl nicht. Ein neueres Anlagenrelease wählen.")
        if input(f"{action}? [j/N]: ").strip().lower() not in ("j", "ja"):
            print("Installation abgebrochen.")
            return
        save_token(TOKEN_FILE, token)
        subprocess.run(["bash", entry], cwd=checkout, check=True)
        print("Installation abgeschlossen.")


if __name__ == "__main__":
    try:
        install()
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("\nInstallation abgebrochen.") from None
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(str(error)) from None
    except subprocess.CalledProcessError:
        raise SystemExit("Ein Installationsschritt ist fehlgeschlagen. Die Meldung darüber nennt den Schritt.") from None
