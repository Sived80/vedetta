#!/usr/bin/with-contenv bashio
# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
# Starts Vedetta as a Home Assistant app: reads the options, works out the MQTT broker
# (manual options first, then the Home Assistant mqtt service) and runs a single uvicorn worker.
set -e

# A container of its own (Docker, no Supervisor): the same image starts the other way (docker-run.sh: environment variables, login).
if [ -z "${SUPERVISOR_TOKEN:-}" ]; then
    exec /docker-run.sh
fi

export VEDETTA_DATA_DIR=/data
export VEDETTA_PORT="$(bashio::app.ingress_port)"
export VEDETTA_INGRESS_ONLY=1
LOG_LEVEL="$(bashio::config 'log_level')"
export VEDETTA_LOG_LEVEL="${LOG_LEVEL}"

if bashio::config.has_value 'interface'; then
    export VEDETTA_IFACE="$(bashio::config 'interface')"
fi

# The functions that reach the internet: all on unless the options say otherwise (app/external.py reads these).
export VEDETTA_INTERNET_PUBLIC_IP="$(bashio::config 'internet_public_ip')"
export VEDETTA_INTERNET_PATH="$(bashio::config 'internet_path')"
export VEDETTA_INTERNET_MAC_DB="$(bashio::config 'internet_mac_database')"
if bashio::config.has_value 'internet_path_target'; then
    export VEDETTA_INTERNET_PATH_TARGET="$(bashio::config 'internet_path_target')"
fi

# The hour of the nightly maintenance (app/maintenance.py reads it; empty = 03:00).
if bashio::config.has_value 'night_hour'; then
    export VEDETTA_NIGHT_HOUR="$(bashio::config 'night_hour')"
fi

# MQTT: manual options win over the service ones.
if bashio::config.has_value 'mqtt_host'; then
    export VEDETTA_MQTT_HOST="$(bashio::config 'mqtt_host')"
    export VEDETTA_MQTT_PORT="$(bashio::config 'mqtt_port')"
    export VEDETTA_MQTT_USER="$(bashio::config 'mqtt_username')"
    export VEDETTA_MQTT_PASSWORD="$(bashio::config 'mqtt_password')"
    bashio::log.info "MQTT: manual broker ${VEDETTA_MQTT_HOST}"
elif bashio::services.available 'mqtt'; then
    export VEDETTA_MQTT_HOST="$(bashio::services mqtt 'host')"
    export VEDETTA_MQTT_PORT="$(bashio::services mqtt 'port')"
    export VEDETTA_MQTT_USER="$(bashio::services mqtt 'username')"
    export VEDETTA_MQTT_PASSWORD="$(bashio::services mqtt 'password')"
    bashio::log.info "MQTT: Home Assistant service ${VEDETTA_MQTT_HOST}"
else
    bashio::log.info "MQTT not configured: publishing to Home Assistant is off"
fi

# nmap and arp-scan: installed at the first start (install-tools.sh, shared with docker-run.sh).
log_info() { bashio::log.info "$*"; }
. /install-tools.sh log_info

cd /app
bashio::log.info "Starting Vedetta on port ${VEDETTA_PORT}"
# The Supervisor cannot watch a port it chose at random: keep-alive.sh watches /healthz (on localhost) and starts a hung service again
# here, also with the watchdog of the app off.
# --timeout-graceful-shutdown 1: the live stream of an open page never ends by itself; after 1 s uvicorn closes it and Vedetta closes properly.
exec /keep-alive.sh /opt/venv/bin/python -m uvicorn app.main:app \
    --host 0.0.0.0 --port "${VEDETTA_PORT}" --workers 1 --log-level "${LOG_LEVEL}" --timeout-graceful-shutdown 1
