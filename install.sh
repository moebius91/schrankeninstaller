#!/usr/bin/env bash
set -euo pipefail

if [[ "${1:-}" == --help || "${1:-}" == -h ]]; then
    printf '%s\n' './install.sh' \
        'Startet die geführte Einrichtung für Debian 13 (amd64) oder Raspberry Pi OS.' \
        'Fragt bei Bedarf nach dem GitHub-Token für die privaten Auslieferungsrepositorys.' \
        'Pi: --install-command richtet schrankenanlage für ein vorhandenes Terminal ein.' \
        'Pi: --update, --prepare-update und --apply-update starten direkt den gewählten Updateweg. --service-confirmed ist für den freigegebenen Servicebereich vorgesehen.' \
        'Pi: sudo schrankenanlage --schedule-update [--target vX.Y.Z] plant ein vorbereitetes Update am nächsten sicheren Betriebsfenster.' \
        'Pi: schrankenanlage --update-status zeigt den laufenden Updateauftrag.' \
        '--check-update vergleicht installierte und veröffentlichte Versionen.' \
        '--rollback: letzten verfügbaren Rückweg nach Bestätigung ausführen.'
    exit 0
fi

# The root service helper supplies this exact, already confirmed terminal operation.
service_confirmed=false
if (( EUID == 0 && $# == 4 )) && [[ "${1:-}" == --prepare-update || "${1:-}" == --apply-update ]] &&
   [[ "${2:-}" == --target && "${3:-}" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ && "${4:-}" == --service-confirmed ]]; then
    service_confirmed=true
fi
if [[ ! -t 0 && "${1:-}" != --check-update && "$service_confirmed" != true ]]; then
    printf '%s\n' 'Bitte in einem interaktiven Terminal starten.' >&2
    exit 1
fi

source /etc/os-release
model=""
if [[ -r /proc/device-tree/model ]]; then
    model=$(tr -d '\000' </proc/device-tree/model)
fi
architecture=$(uname -m)
if [[ "${ID:-}" == debian && "${VERSION_ID:-}" == 13 && "$architecture" == x86_64 ]]; then
    platform=kasse
elif [[ "$model" == *"Raspberry Pi"* || "${ID:-}" == raspbian ]] &&
     [[ "$architecture" == aarch64 || "$architecture" == armv7l ]] &&
     [[ "${VERSION_CODENAME:-}" == bookworm || "${VERSION_CODENAME:-}" == trixie ]]; then
    platform=terminal
else
    printf '%s\n' 'Unterstützt werden Debian 13 (amd64) für Kassenkomponenten und Raspberry Pi OS (Bookworm/Trixie) auf dem Pi.' >&2
    exit 1
fi

installer_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if (( EUID != 0 )); then
    exec sudo -- "${installer_dir}/install.sh" "$@"
fi

if [[ "$(locale charmap 2>/dev/null || true)" != UTF-8 ]]; then
    export LC_ALL=C.UTF-8
fi
# Keep the Python installer and its subprocesses on the same terminal encoding.
export PYTHONIOENCODING=utf-8

if ! command -v git >/dev/null || ! command -v python3 >/dev/null ||
   ! command -v curl >/dev/null || [[ ! -s /etc/ssl/certs/ca-certificates.crt ]]; then
    if [[ "${1:-}" == --check-update ]]; then
        printf 'Die Werkzeuge für die Versionsprüfung fehlen. Den Installer einmal einrichten.\n' >&2
        exit 1
    fi
    apt-get update
    apt-get install -y --no-install-recommends git python3 curl ca-certificates
fi

exec python3 -B "${installer_dir}/install.py" "$platform" "$@"
