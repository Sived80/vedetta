# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The Home Assistant app ships its own AppArmor profile (security rating of Home Assistant: +1 with a profile of the app).

The Supervisor loads vedetta/apparmor.txt at install and update and renames the one profile in it after the app's slug (adjust_profile):
  - the file exists and holds exactly ONE top-level profile (two are refused);
  - it allows the network Vedetta needs: raw sockets (ping, nmap), packet sockets (arp-scan, DHCP listener), netlink;
  - it allows NET_RAW and NET_BIND_SERVICE and no capability outside Docker's default set (never net_admin, sys_admin...);
  - config.yaml does not turn AppArmor off (apparmor: false would cost a point instead)."""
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


DEFAULT_SET = {"chown", "dac_override", "fowner", "fsetid", "kill", "setgid", "setuid", "setpcap", "setfcap", "mknod", "sys_chroot",
               "audit_write", "net_raw", "net_bind_service"}
path = ROOT / "vedetta" / "apparmor.txt"
check(path.is_file(), "vedetta/apparmor.txt exists")
text = path.read_text(encoding="utf-8") if path.is_file() else ""
profiles = re.findall(r"^profile ([^ ]+)", text, re.MULTILINE)
check(profiles == ["vedetta"], "exactly one top-level profile, named after the app: %s" % profiles)
check(text.count("{") == text.count("}") and text.count("{") >= 1, "the braces of the profile are balanced")
for rule in ("network inet raw", "network packet raw", "network netlink raw", "network inet dgram", "network inet stream"):
    check(re.search(r"^\s*%s,\s*$" % re.escape(rule), text, re.MULTILINE) is not None, "allows %s" % rule)
caps = set(re.findall(r"^\s*capability ([a-z_]+),", text, re.MULTILINE))
check({"net_raw", "net_bind_service"} <= caps, "allows NET_RAW and NET_BIND_SERVICE: %s" % sorted(caps))
check(caps <= DEFAULT_SET, "no capability outside Docker's default set: %s" % sorted(caps - DEFAULT_SET))
check(not re.search(r"^\s*(mount|ptrace|change_profile|pivot_root)\b", text, re.MULTILINE), "no mount, ptrace or change of profile")
config = (ROOT / "vedetta" / "config.yaml").read_text(encoding="utf-8")
check(not re.search(r"^apparmor:\s*(false|no)\b", config, re.MULTILINE), "config.yaml does not turn AppArmor off")

print("FAILED: %d" % failed if failed else "ALL OK")
sys.exit(1 if failed else 0)
