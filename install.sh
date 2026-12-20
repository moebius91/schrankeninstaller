#!/usr/bin/env bash
set -euo pipefail

if [[ "${1:-}" == --help || "${1:-}" == -h ]]; then
    printf '%s\n' './install.sh' \
        'Startet die geführte Einrichtung für Debian 13 (amd64).' \
        'Fragt bei Bedarf nach einem GitHub-Token mit Lesezugriff auf moebius91/schrankenzentrale.'
    exit 0
fi

if [[ $# != 0 ]]; then
    printf '%s\n' 'Aufruf: ./install.sh [--help]' >&2
    exit 2
fi

if [[ ! -t 0 ]]; then
    printf '%s\n' 'Bitte in einem interaktiven Terminal starten.' >&2
    exit 1
fi

source /etc/os-release
if [[ "${ID:-}" != debian || "${VERSION_ID:-}" != 13 || "$(uname -m)" != x86_64 ]]; then
    printf '%s\n' 'Dieser Installer ist für die Kasse auf Debian 13 (amd64) vorgesehen.' \
        'Auf einem Raspberry Pi den Terminal-Installer oder das vorbereitete SD-Karten-Image verwenden.' >&2
    exit 1
fi

installer_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if (( EUID != 0 )); then
    exec sudo -- "${installer_dir}/install.sh"
fi

if [[ "$(locale charmap 2>/dev/null || true)" != UTF-8 ]]; then
    export LC_ALL=C.UTF-8
fi
# Keep the Python installer and its subprocesses on the same terminal encoding.
export PYTHONIOENCODING=utf-8

if ! command -v git >/dev/null || ! command -v python3 >/dev/null ||
   ! command -v curl >/dev/null || [[ ! -s /etc/ssl/certs/ca-certificates.crt ]]; then
    apt-get update
    apt-get install -y --no-install-recommends git python3 curl ca-certificates
fi

exec python3 -B "${installer_dir}/install.py"
