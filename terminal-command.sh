#!/usr/bin/env bash
# Managed by Schrankeninstaller (terminal command)
set -euo pipefail

case "${1:-}" in
    --schedule-update)
        shift
        exec /usr/local/sbin/schranken-service-control schedule "$@"
        ;;
    --update-status)
        if (( $# != 1 )); then exit 2; fi
        exec /usr/local/sbin/schranken-service-control status terminal
        ;;
    --version)
        exec /usr/local/lib/schrankeninstaller/terminal-version "$@"
        ;;
    --update|--prepare-update|--apply-update|--rollback|--check-update|--help|-h)
        exec /opt/schrankeninstaller/install.sh "$@"
        ;;
    *)
        printf 'Aufruf: schrankenanlage --version oder schrankenanlage --help\n' >&2
        exit 2
        ;;
esac
