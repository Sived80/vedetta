#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
# Runs Vedetta and keeps it alive in this container: three /healthz in a row without an answer (a hung service, a host frozen for minutes)
# stop the server and start it again here, without waiting for the watchdog of the Supervisor (often off) or the restart policy of Docker.
# A server that ends by itself ends this script with its exit code, as before. SIGTERM or SIGINT (the container stopping) go to the server.
#   keep-alive.sh <command...>        (run.sh and docker-run.sh: the uvicorn command; /healthz answers on 127.0.0.1:VEDETTA_PORT)
grace="${VEDETTA_WATCH_GRACE:-180}"
every="${VEDETTA_WATCH_EVERY:-60}"
limit="${VEDETTA_WATCH_FAILS:-3}"
kill_after="${VEDETTA_WATCH_KILL_AFTER:-15}"
url="http://127.0.0.1:${VEDETTA_PORT}/healthz"
flag="${TMPDIR:-/tmp}/vedetta-hung.$$"
child=""
watcher=""
stopping=0

warn() { printf '[%s] WARNING: %s\n' "$(date +%H:%M:%S)" "$1"; }

# In the background: after the start-up grace, one /healthz every $every seconds; $limit failures in a row mark the server as hung
# and stop it (SIGTERM, then SIGKILL: a blocked event loop may never handle the first).
# Its sleeps run in the background, so that stopping the watcher stops them too (none is left behind at every restart).
watch() {
    nap=""
    trap '[ -n "$nap" ] && kill "$nap" 2> /dev/null; exit 0' TERM
    sleep "$grace" & nap=$!; wait "$nap"
    fails=0
    while :; do
        sleep "$every" & nap=$!; wait "$nap"
        if curl -fs -m 10 "$url" > /dev/null; then fails=0; else fails=$((fails + 1)); fi
        if [ "$fails" -ge "$limit" ]; then
            : > "$flag"
            kill -TERM "$1" 2> /dev/null
            sleep "$kill_after" & nap=$!; wait "$nap"
            kill -KILL "$1" 2> /dev/null
            exit 0
        fi
    done
}

trap 'stopping=1; [ -n "$child" ] && kill -TERM "$child" 2> /dev/null' TERM INT

while :; do
    rm -f "$flag"
    "$@" &
    child=$!
    watch "$child" &
    watcher=$!
    wait "$child"
    code=$?
    if [ "$stopping" = 1 ]; then
        wait "$child" 2> /dev/null      # the first wait ends with the signal: this one waits for the server
        kill "$watcher" 2> /dev/null
        rm -f "$flag"
        exit 0
    fi
    kill "$watcher" 2> /dev/null
    wait "$watcher" 2> /dev/null
    if [ -e "$flag" ]; then
        warn "Vedetta does not answer: started again"
        continue
    fi
    exit "$code"
done
