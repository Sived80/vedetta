# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""An open SSH port whose host key is DSA is not a clue for "server". DSA host keys are off by default in OpenSSH since 7.0 (2015) and
gone since 9.8 (2024): a device that still offers one runs an old embedded firmware (an access point, a repeater), not a server.
Real case (issue #126): two identical Wi-Fi repeaters, one in the network group, the other in the servers group because its full port
search also found SSH with a DSA key: 4 points (SSH) against 3 (the word "repeater"). In 43 real exports only two devices offer a DSA
key, both access points. RSA, ECDSA and Ed25519 keep counting for "server" as before. A rule of the SSH standard, not of a brand.
Addresses and key fingerprints are made up.
    python tests/check_ssh_dsa_not_server.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.ha import ha_type_evidence as te  # noqa: E402


def card(hostkey, name="10.0.0.60"):
    return {"ip": "10.0.0.60", "name": name, "extra": {"ssh_hostkey": hostkey} if hostkey else {},
            "scanned_ports": [{"label": "22 · OpenSSH", "confirmed": True, "category": "remote"}]}


def server_points(c):
    return [e for e in te.type_evidence(dict(c)) if e["group"] == "server" and e["family"].startswith("port:22")]


assert not server_points(card("1024 aa:bb:cc:dd:ee:ff:00:11:22:33:44:55:66:77:88:99 (DSA)")), "a DSA key: no points to server"
assert not server_points(card("1024 aa:bb:cc:dd:ee:ff:00:11:22:33:44:55:66:77:88:99 (dsa)")), "any case"
for algo in ("RSA", "ECDSA", "ED25519"):
    assert server_points(card("256 aa:bb:cc:dd:ee:ff:00:11:22:33:44:55:66:77:88:99 (%s)" % algo)), algo + " still counts for server"
assert server_points(card(None)), "no key read: SSH still counts for server as before"

# the real case: a repeater with SSH and a DSA key, the word in its name, goes to the network devices group
rep = card("1024 aa:bb:cc:dd:ee:ff:00:11:22:33:44:55:66:77:88:99 (DSA)", name="Hall repeater")
scores = te.type_scores(dict(rep))
assert scores.get("router", 0) > scores.get("server", 0), scores
print("check_ssh_dsa_not_server: ok")
