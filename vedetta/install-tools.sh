#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
# Nmap and arp-scan are not in the published image (their licences: THIRD_PARTY_NOTICES.md, decision C of 20/11): they are installed
# from Alpine Linux when the container starts the first time (and after an update, which makes a new container); a restart of the same
# container finds them, and so does an image built FROM ours with the tools in it (docs/DOCKER.md, "Tools inside the image"): then nothing is
# downloaded. A failed install does not stop the app: it starts without them and the install is tried again every 10 minutes.
# The versions in use are written in the log at every start (discussion #79: they are the one part the signed image does not fix).
# Used by run.sh (app of Home Assistant) and docker-run.sh (Docker). $1 = the command that writes a line in the log.
log="${1:-echo}"
tools_missing() { ! command -v nmap > /dev/null 2>&1 || ! command -v arp-scan > /dev/null 2>&1; }
install_tools() { apk add --no-cache --quiet nmap nmap-scripts arp-scan; }
# "nmap 7.99, nmap-scripts 7.99-r0, arp-scan 1.10.0": from the programs themselves (also when they did not come from apk), the scripts
# from apk or, without it, only whether they are there; "?" when a program gives no version. In a subshell that never stops early: run.sh of
# the app sources this file with errexit and pipefail on (bashio), and a failing `apk list` emptied the whole line there (#83).
tool_versions() (
    set +e
    if (set +o pipefail) 2>/dev/null; then set +o pipefail; fi      # tried in a subshell first: dash has no pipefail and stops on a bad set
    nmap_v=$(nmap --version 2>/dev/null | awk '/^Nmap version/ {print $3; exit}')
    arp_v=$(arp-scan --version 2>&1 | awk 'NR == 1 && $1 == "arp-scan" {print $2}')
    scripts_v=$(apk list --installed nmap-scripts 2>/dev/null | sed -n 's/^nmap-scripts-\([^ ]*\) .*/\1/p' | head -n 1)
    if [ -z "$scripts_v" ]; then
        if [ -d /usr/share/nmap/scripts ]; then scripts_v="present"; else scripts_v="missing"; fi
    fi
    echo "nmap ${nmap_v:-?}, nmap-scripts ${scripts_v}, arp-scan ${arp_v:-?}"
)
if tools_missing; then
    "$log" "Installing nmap and arp-scan from Alpine Linux"
    for try in 1 2 3; do
        if install_tools; then break; fi
        sleep 10
    done
    if tools_missing; then
        "$log" "nmap and arp-scan could not be installed (no internet?): Vedetta starts without them and tries again every 10 minutes"
        ( while sleep 600; do if install_tools; then "$log" "nmap and arp-scan installed: $(tool_versions)"; break; fi; done ) &
    fi
fi
if ! tools_missing; then
    "$log" "Network tools: $(tool_versions)"
fi
# The two capabilities Vedetta needs come from the default set of the container (the app asks Home Assistant for no extra privilege):
# NET_RAW (bit 13: ping, arp-scan, nmap) and NET_BIND_SERVICE (bit 10: the passive DHCP listener on UDP 67). One clear line if one is missing.
cap_eff=$(awk '/^CapEff:/ {print $2}' /proc/self/status 2>/dev/null)
if [ -n "$cap_eff" ]; then
    caps=$((0x$cap_eff))
    [ $(( (caps >> 13) & 1 )) -eq 1 ] || "$log" "WARNING: the container has no NET_RAW capability: ping, arp-scan and nmap cannot work (check the capabilities given to the container)"
    [ $(( (caps >> 10) & 1 )) -eq 1 ] || "$log" "WARNING: the container has no NET_BIND_SERVICE capability: the passive DHCP listener (UDP 67) cannot start"
fi
