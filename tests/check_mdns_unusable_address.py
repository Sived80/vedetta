# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""An mDNS announcement can name an address no device can have: a service bound to every interface announces 0.0.0.0 (#125 export,
a _wyoming._tcp service), others 127.0.0.1. Such a record was kept as a card of its own under that address. Now it is dropped; a
normal address is kept as before. All values invented."""
import os
import sys
import tempfile

os.environ["VEDETTA_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.scan import mdns_listener  # noqa: E402

failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    if not cond:
        failed += 1


mdns_listener.by_ip.clear()
mdns_listener.by_mac.clear()
for ip in ("0.0.0.0", "127.0.0.1", "224.0.0.251", "255.255.255.255"):
    mdns_listener.record(ip, "_wyoming._tcp", "voice-box", "")
    check(ip not in mdns_listener.by_ip, f"{ip} is not kept")
mdns_listener.record("192.168.1.57", "_wyoming._tcp", "voice-box", "")
check("192.168.1.57" in mdns_listener.by_ip, "a normal address is kept")

print("FAILED: %d" % failed if failed else "ALL OK")
sys.exit(1 if failed else 0)
