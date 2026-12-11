# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A phone that rotates its private MAC is followed (discussion #123). Seen on a real export: an Android phone changed its private MAC twice in
a week, each time with the same DHCP name and fingerprint, a few minutes after the old one stopped, and Vedetta announced a new device:
1. the DHCP client identifier of Android and iOS is "01" + the MAC itself: it changes with the MAC and says nothing more than the MAC does.
   It was scored as a different device (the strongest field against); now it is left out (a real identifier, a DUID, still counts);
2. three MACs in a row (A -> B -> C) also gave the long jump A -> C, so A had two successors and C two predecessors and the rule "in doubt,
   nothing" dropped all of them; now a jump that two steps explain is not a candidate;
3. a name that another device online at the same time also sends (the default "iPhone" of two phones) is no evidence of being the same device.
Pure (maclayer.features_for_linking, macidentity.successions); made-up names and addresses only.
    python tests/check_mac_succession_rotating.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import macidentity, maclayer  # noqa: E402

H = 3600.0
A, B, C = "DA:00:00:00:00:31", "DA:00:00:00:00:32", "DA:00:00:00:00:33"      # private (0xDA: locally administered)
FP = "android-dhcp-17|1,3,6,15,26,28,51,58,59,43,114,108"


def own_id(mac: str) -> str:
    return "01" + mac.replace(":", "").lower()


def dev(host, fp, cid, start, end, ip="10.20.30.40") -> dict:
    f = {"first": start, "last": end, "ips": [ip], "sessions": [(start, end, (ip,))], "hostname": host, "fingerprint": fp}
    if cid:
        f["client_id"] = cid
    return f


def population() -> dict:
    out = {}
    for i, (host, fp) in enumerate([("tv-lounge", "linux|1,3"), ("printer-x", "hp|1,3,6"), ("laptop-q", "win|1,3,6,15"), ("nas-z", "linux|1,3,6"),
                                    ("cam-1", "cam|1,3"), ("cam-2", "cam|1,3"), ("plug-7", "esp|1,3,28")]):
        out["3C:00:00:00:02:%02X" % i] = dev(host, fp, None, 0.0, 200 * H, ip="10.20.30.%d" % (100 + i))
    return out


# 1) one change: the client identifier is the MAC itself, so it is not evidence against
feats = maclayer.drop_mac_client_ids({**population(), A: dev("zylo-phone", FP, own_id(A), 0.0, 48 * H), B: dev("zylo-phone", FP, own_id(B), 48 * H + 180, 60 * H)})
assert "client_id" not in feats[A] and "client_id" not in feats[B], "an identifier made of the MAC is left out"
assert macidentity.successions(feats) == {B: A}, macidentity.successions(feats)
# a real identifier (a DUID, not the MAC) that differs still says two devices
duid = maclayer.drop_mac_client_ids({**population(), A: dev("zylo-phone", FP, "ff00000001000100aa", 0.0, 48 * H),
                                     B: dev("zylo-phone", FP, "ff00000001000100bb", 48 * H + 180, 60 * H)})
assert duid[A]["client_id"] == "ff00000001000100aa" and macidentity.successions(duid) == {}, "a real, different identifier still counts against"

# 2) two changes in a row: both steps, not nothing
chain = maclayer.drop_mac_client_ids({**population(), A: dev("zylo-phone", FP, own_id(A), 0.0, 40 * H),
                                      B: dev("zylo-phone", FP, own_id(B), 40 * H + 300, 100 * H), C: dev("zylo-phone", FP, own_id(C), 100 * H + 180, 120 * H)})
assert macidentity.successions(chain) == {B: A, C: B}, macidentity.successions(chain)
# two phones that could each follow the same old one are still a doubt: nothing
twins = maclayer.drop_mac_client_ids({**population(), A: dev("zylo-phone", FP, own_id(A), 0.0, 40 * H),
                                      B: dev("zylo-phone", FP, own_id(B), 40 * H + 300, 60 * H, ip="10.20.30.41"),
                                      C: dev("zylo-phone", FP, own_id(C), 40 * H + 400, 60 * H, ip="10.20.30.42")})
assert macidentity.successions(twins) == {}, macidentity.successions(twins)

# 3) a name that another device online at the same time also sends is not the device's own
home = "DA:00:00:00:00:44"
generic = maclayer.drop_mac_client_ids({**population(), home: dev("iPhone", "|1,121,3,6,15,108,114", own_id(home), 0.0, 200 * H, ip="10.20.30.50"),
                                        A: dev("iPhone", "|1,121,3,6,15,108,114", own_id(A), 10 * H, 20 * H),
                                        B: dev("iPhone", "|1,121,3,6,15,108,114", own_id(B), 20 * H + 200, 30 * H)})
assert macidentity.successions(generic) == {}, ("a guest phone named like the phone of the house", macidentity.successions(generic))
print("ALL OK")
