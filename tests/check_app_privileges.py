# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The Home Assistant app asks for no network privilege it does not use (code review of 1.1.0, point 3).

Vedetta only reads the network: raw packets for ping, arp-scan and nmap (NET_RAW) and the passive DHCP listener on UDP 67, a port below 1024
(NET_BIND_SERVICE, in the default set Docker gives every app). Nothing changes interfaces, routes, ARP or firewall entries, which is what
NET_ADMIN is for, and the Docker mode already runs with cap_drop ALL + NET_RAW + NET_BIND_SERVICE. So:
  - config.yaml asks for no privilege at all: NET_RAW and NET_BIND_SERVICE are in the default set (security rating of Home Assistant:
    any of NET_RAW, NET_ADMIN... costs a point), and install-tools.sh warns in the log when one of them is missing;
  - the docs that list the permissions (DOCS.md, docs/INSTALLATION.md) do not name NET_ADMIN;
  - no code writes the network configuration (ip link/addr/route/neigh changes, iptables, SIOCSARP...), which would need it again."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    if not cond:
        failed += 1


config = (ROOT / "vedetta" / "config.yaml").read_text(encoding="utf-8")
block = re.search(r"^privileged:\n((?:[ \t]+- .*\n)+)", config, re.MULTILINE)
asked = re.findall(r"- *(\S+)", block.group(1)) if block else []
check(block is None and asked == [], "config.yaml asks for no extra privilege: %s" % asked)
tools = (ROOT / "vedetta" / "install-tools.sh").read_text(encoding="utf-8")
check("CapEff" in tools and "13) & 1" in tools and "10) & 1" in tools, "install-tools.sh warns when NET_RAW or NET_BIND_SERVICE is missing")
check("host_network: true" in config, "the host network stays (ARP, mDNS, SSDP and DHCP need the LAN itself)")

for doc in ("vedetta/DOCS.md", "docs/INSTALLATION.md"):
    text = (ROOT / doc).read_text(encoding="utf-8")
    check("NET_ADMIN" not in text, "%s does not name NET_ADMIN" % doc)
    check("NET_RAW" in text and "default set" in text, "%s says NET_RAW comes from the default set" % doc)

WRITES = re.compile(r"ip\"?,\s*\"?(link|addr|route)\"?,\s*\"?(set|add|del|replace|flush)|neigh\"?,\s*\"?(add|del|replace|change|flush)"
                    r"|SIOCSARP|SIOCSIFFLAGS|iptables|nft |ethtool|\barp -[sd]\b")
hits = [f"{p.relative_to(ROOT)}:{i}" for p in sorted((ROOT / "vedetta").rglob("*")) if p.suffix in (".py", ".sh") and p.is_file()
        for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1) if WRITES.search(line)]
check(not hits, "no code writes the network configuration: %s" % hits)

print("FAILED: %d" % failed if failed else "ALL OK")
sys.exit(1 if failed else 0)
