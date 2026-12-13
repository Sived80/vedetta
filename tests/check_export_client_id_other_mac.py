# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A DHCP client identifier can carry a MAC that is NOT the MAC the request came from: a device that joins with a private (random) MAC
may still send its hardware MAC as its client identifier ("01" + MAC), and an RFC 4361 identifier ("ff" + IAID + DUID) holds a MAC in its
DUID-LL / DUID-LLT. The export learned only the MACs of the devices (the board, dhcp_seen keys, mDNS, Home Assistant), so such a MAC
stayed readable in dhcp_seen.json, and the final check, which looks for the MACs it learned, did not see it. Now the export learns the
MAC inside every client identifier too. All values invented."""
import json
import os
import sys
import tempfile

os.environ["VEDETTA_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.export import export_zip  # noqa: E402
from app import macaddr  # noqa: E402
from app.scan import dhcp  # noqa: E402

failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    if not cond:
        failed += 1


HW = "3c:71:bf:5a:19:e4"            # the hardware MAC, only inside the client identifier
LL = "a8:03:2a:44:7c:d0"            # inside a DUID-LL
LLT = "70:85:c2:0b:6e:31"           # inside a DUID-LLT
flat = {m: m.replace(":", "") for m in (HW, LL, LLT)}
dhcp.seen.clear()
dhcp.seen.update({
    "06:1f:9a:3e:52:c7": {"hostname": "meter", "client_id": "01" + flat[HW], "ip": "192.168.1.81"},
    "0a:2b:4c:6d:8e:9f": {"client_id": "ff" + "1a2b3c4d" + "0003" + "0001" + flat[LL]},
    "0e:aa:bb:cc:dd:ee": {"client_id": "ff" + "00000001" + "0001" + "0001" + "2c3d4e5f" + flat[LLT]},
    "12:34:56:78:9a:bc": {"client_id": "ff" + "00000001" + "0002" + "0000ab11" + "0123456789abcdef"},   # DUID-EN: no MAC in it
})

client_id_mac = getattr(macaddr, "client_id_mac", lambda cid: None)    # missing before the fix: the masking checks still run
check(client_id_mac("01" + flat[HW]) == HW, "\"01\" + 12 hex digits gives the MAC")
check(client_id_mac("ff1a2b3c4d00030001" + flat[LL]) == LL, "an RFC 4361 identifier with a DUID-LL gives its MAC")
check(client_id_mac("ff00000001000100012c3d4e5f" + flat[LLT]) == LLT, "an RFC 4361 identifier with a DUID-LLT gives its MAC")
check(client_id_mac("ff0000000100020000ab110123456789abcdef") is None, "a DUID-EN holds no MAC")
check(client_id_mac("0068656c6c6f") is None and client_id_mac(None) is None, "a text identifier or none gives nothing")

anon = export_zip._collect([])
out = json.dumps(anon.data(dict(dhcp.seen))).lower()
for name, mac in (("hardware MAC", HW), ("DUID-LL", LL), ("DUID-LLT", LLT)):
    check(flat[mac] not in out, f"the {name} inside a client identifier is masked")
check(bool(anon.leaks("left: 01" + flat[HW])), "the final check knows that MAC")
raw_duid = {"client_id": "ff1a2b3c4d00030001" + flat[LL]}
check(anon.leaks_data(raw_duid) == ["MAC address"], "the final check finds a real MAC left at the end of a DUID")
check(anon.leaks_data(anon.data(raw_duid)) == [], "and not once it is masked")
check("0123456789abcdef" in out, "the rest of a DUID-EN is left alone")

print("FAILED: %d" % failed if failed else "ALL OK")
sys.exit(1 if failed else 0)
