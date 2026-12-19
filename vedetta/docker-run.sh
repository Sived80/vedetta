#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
# Starts Vedetta as a container of its own (Docker, for Home Assistant Container): the settings come from environment variables and
# secret files (DOCKER.md), the page has a login (app/access.py), the port is VEDETTA_PORT (8765). One uvicorn worker, as in the app.
set -eu

log() { printf '%s [docker-run] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*"; }

export VEDETTA_MODE=docker
export VEDETTA_DATA_DIR="${VEDETTA_DATA_DIR:-/data}"
export VEDETTA_PORT="${VEDETTA_PORT:-8765}"
LOG_LEVEL="$(printf '%s' "${VEDETTA_LOG_LEVEL:-info}" | tr 'A-Z' 'a-z')"
case "$LOG_LEVEL" in debug|info|warning|error) ;; *) LOG_LEVEL=info ;; esac
export VEDETTA_LOG_LEVEL="$LOG_LEVEL"
case "$VEDETTA_PORT" in ''|*[!0-9]*) log "VEDETTA_PORT must be a number (got '${VEDETTA_PORT}')"; exit 1 ;; esac

if ! mkdir -p "$VEDETTA_DATA_DIR" 2>/dev/null || ! [ -w "$VEDETTA_DATA_DIR" ]; then
    log "The data folder ${VEDETTA_DATA_DIR} is not writable: mount a volume there (see DOCKER.md)"
    exit 1
fi
chmod 700 "$VEDETTA_DATA_DIR" 2>/dev/null || true      # the map of the network, the password hash and the sessions: for the owner only

if [ -n "${VEDETTA_HA_URL:-}" ]; then
    # Only scheme, host and port: a user and a password written in the address by mistake never reach the log (the app refuses them).
    log "Home Assistant: $(printf '%s' "$VEDETTA_HA_URL" | sed -E 's#^([A-Za-z]+://)[^/@]*@#\1#; s#^([A-Za-z]+://[^/]*).*#\1#')"
else
    log "Home Assistant not configured (VEDETTA_HA_URL): Vedetta works on its own, without the data of Home Assistant"
fi

. /install-tools.sh log

cd /app
# The login through a reverse proxy (VEDETTA_AUTH_HEADER, app/auth/header.py): with a configuration that would let anyone write the
# header, Vedetta does not start. Off, or right: one line about it at most. VEDETTA_PEER_KEPT says to the app that uvicorn runs with
# --no-proxy-headers below (the header mode is refused without it: another start could let X-Forwarded-For stand for the peer).
export VEDETTA_PEER_KEPT=1
if ! guard="$(/opt/venv/bin/python -m app.auth.header)"; then
    log "${guard}"
    exit 1
fi
[ -z "${guard}" ] || log "${guard}"

log "Starting Vedetta on port ${VEDETTA_PORT}"
# Behind a reverse proxy the scheme and the address of the client come from X-Forwarded-* only for the proxies listed in
# VEDETTA_TRUSTED_PROXIES (default: the host itself, 127.0.0.1); anyone else cannot pretend to be HTTPS or another address. The app does
# it itself (app/forwarded.py), after keeping the address that really opened the connection: so uvicorn runs with --no-proxy-headers.
# keep-alive.sh: the same self-watch as the app of Home Assistant (a hung service is started again in this container); /healthz
# answers only inside the container.
# --timeout-graceful-shutdown 1: the live stream of an open page never ends by itself; after 1 s uvicorn closes it and Vedetta closes properly.
exec /keep-alive.sh /opt/venv/bin/python -m uvicorn app.main:app \
    --host "${VEDETTA_BIND:-0.0.0.0}" --port "${VEDETTA_PORT}" --workers 1 --log-level "${LOG_LEVEL}" --timeout-graceful-shutdown 1 \
    --no-proxy-headers --no-server-header
