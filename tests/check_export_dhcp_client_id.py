# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The DHCP client identifier carries the MAC of the device behind the hardware type: "01" (Ethernet) + 12 hex digits ("01aabbcc112233").
The masked export replaced a MAC written as 12 hex digits only when no other hex digit touched it, so the "01" in front kept the real MAC
readable in dhcp_seen.json, and the final check that looks for what stayed readable missed it for the same reason. Now:
  - text() and data() mask the MAC inside a client identifier (the "01" stays, the MAC becomes the placeholder's 12 digits);
  - the final check finds a real MAC left in that form;
  - a longer run of hex digits that only contains the MAC by chance (a hash) is left alone, as before."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vedetta"))
from app.export.anonymize import Anonymizer  # noqa: E402

failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    if not cond:
        failed += 1


MAC = "a4:cf:12:3b:5d:7e"            # invented
FLAT = MAC.replace(":", "")
a = Anonymizer()
a.add_mac(MAC)
fake = a._macs[MAC].replace(":", "")

text = a.text(f"client id 01{FLAT} from the device")
check(FLAT not in text.lower(), "a client identifier in a text keeps no real MAC: " + text)
check(f"01{fake}" in text.lower(), "the hardware type stays, the MAC becomes its placeholder")
check(a.text(f"01{FLAT.upper()}").lower() == f"01{fake}", "upper case too")

data = a.data({"aa:bb:cc:00:00:01": {"client_id": f"01{FLAT}", "name": "x"}})
check(FLAT not in str(data).lower(), "the client_id field of dhcp_seen is masked: " + str(data))

check(a.leaks(f"left: 01{FLAT}"), "the final check finds a real MAC left inside a client identifier")
long_hash = "9f" + FLAT + "e3d1"
check(a.text(long_hash) == long_hash, "a longer run of hex digits (a hash) is left alone")
check(a.text(FLAT) == fake, "the plain 12 digits are still masked, as before")

print("FAILED: %d" % failed if failed else "ALL OK")
sys.exit(1 if failed else 0)
