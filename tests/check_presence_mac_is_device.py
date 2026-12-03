# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A card is the device of its MAC, by elimination (#97). A card without a usable link used to be online by whoever answered at its address and
took that MAC: with short DHCP leases another device got the address and the card (shared with Home Assistant) followed that device. Now another
MAC at the address is another device, unless the elimination says the MAC names no single device:
  - both MACs private: a phone that rotates its private MAC (the card goes on, as before);
  - the MAC that answers, or the card's own, is lent, virtual or on two addresses at once (macverdict): the rule of the address;
  - a conflict is two devices at one address: each MAC is still one device, so it counts (a tablet back with the address a phone holds);
  - the card never had a device MAC: the rule of before (the first answer).
A burnt-in MAC that answers before the verdict knows it is not taken: a card off for a few minutes harms nobody, a card that took another device does.
All values are invented.
    python tests/check_presence_mac_is_device.py"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import macverdict  # noqa: E402
from app.scan.presence import complete_with_arp  # noqa: E402

IP = "192.168.77.43"
PHONE_PRIVATE, PHONE_PRIVATE_NEXT = "CA:11:22:33:44:01", "9E:11:22:33:44:02"
BIKE = "00:1C:B3:00:00:03"                   # burnt-in
TABLET, PHONE = "00:1B:63:00:00:04", "00:1B:63:00:00:05"
REPEATER = "00:1D:0F:00:00:06"


def view(arp: dict):
    async def task():
        return arp
    return task()


def answer(card: dict, mac: str, also=None) -> dict:
    host = {"mac": mac, **({"also": also} if also else {})}
    return asyncio.run(complete_with_arp({"online": False}, card, IP, view({IP: host})))


def card(last_mac):
    return {"id": "scan-192-168-77-43", "ip": IP, "link": None, "last_mac": last_mac.lower() if last_mac else None, "links_of_others": frozenset()}


macverdict.refresh({PHONE_PRIVATE: "private", PHONE_PRIVATE_NEXT: "private", BIKE: "normal", TABLET: "normal", PHONE: "normal", REPEATER: "lender"})

# #97: the address of a phone (private MAC) goes to a bike computer (burnt-in): not the phone's card
r = answer(card(PHONE_PRIVATE), BIKE)
assert r.get("online") is False and not r.get("mac"), r
# #97: a tablet and a phone with burnt-in MACs swap addresses: not the tablet's card
r = answer(card(TABLET), PHONE)
assert r.get("online") is False and not r.get("mac"), r
# a burnt-in card and a private MAC at its address: another device too
assert answer(card(TABLET), PHONE_PRIVATE).get("online") is False

# its own MAC: online, its MAC
r = answer(card(TABLET), TABLET)
assert r.get("online") is True and r.get("mac").upper() == TABLET, r
# a phone that rotates its private MAC: the card goes on, with the new MAC
r = answer(card(PHONE_PRIVATE), PHONE_PRIVATE_NEXT)
assert r.get("online") is True and r.get("mac").upper() == PHONE_PRIVATE_NEXT, r
# a repeater answering for the device behind it (a lent MAC): the rule of the address
r = answer(card(TABLET), REPEATER)
assert r.get("online") is True, r
# a card that never had a MAC: the first answer
assert answer(card(None), BIKE).get("mac") == BIKE
# its MAC among two answers (a host with two interfaces): its own
assert answer(card(TABLET), PHONE, also=[TABLET]).get("mac").upper() == TABLET

# a burnt-in MAC the verdict does not know yet: not taken (the verdict needs a few minutes to call a repeater one)
r = answer(card(TABLET), "00:1E:C2:00:00:07")
assert r.get("online") is False, r
# #97: a tablet back with an old lease while the phone holds the address: the verdict calls both a conflict, each is still one device
macverdict.refresh({TABLET: "conflict", PHONE: "conflict"})
r = answer(card(PHONE), TABLET)
assert r.get("online") is False and not r.get("mac"), r
assert answer(card(PHONE), PHONE).get("online") is True
# a card whose own MAC is lent or on two addresses: the rule of the address
macverdict.refresh({TABLET: "multi_address", PHONE: "normal"})
assert answer(card(TABLET), PHONE).get("online") is True
print("ALL OK")
