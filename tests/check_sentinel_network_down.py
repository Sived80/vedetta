# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""1.3: one message when a whole network goes down, not one line per watched device. Observed before the change (a VLAN of 8 watched
cameras, the router stops answering for an hour): a network behind the router gave 2 messages of 8 lines; the main network, whose cards go
offline over three cycles, gave 5 messages. Now: one "network down" when every card of the network is offline (the watched downs not yet
due are taken along), one "network back" when they return (it waits up to GROUP_BACK_WAIT_S for the late ones), also across a restart.
A network that is down only in part, or with one watched card, keeps the lines of each device. The events on the bus of Home Assistant stay
one per device (automations use them). Names and addresses are made up."""
import os
import sys
import tempfile

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import sentinel as S  # noqa: E402
from app.ha import ha_notify  # noqa: E402

T0 = 1_000_000.0
CAMS = {f"10.0.30.{10 + i}": f"Camera {i + 1}" for i in range(8)}
NAS = "10.0.30.99"


class World:
    """The cards of one VLAN "Cameras" (8 watched cameras, and a NAS nobody watches) and which are offline."""
    def __init__(self, with_nas_online=False):
        self.s = S.Sentinel()
        self.offline = set()
        self.nas_online = with_nas_online

    def change(self, card, online, now):
        (self.offline.discard if online else self.offline.add)(card)
        self.s.presence(card, online, now, watched=card in CAMS, label=CAMS.get(card, "NAS"), ip=card)

    def due(self, now):
        cards = list(CAMS) + [NAS]
        net_of = lambda c: ("cams", "Cameras") if c in cards else None        # noqa: E731
        out = lambda n: n == "cams" and all(c in self.offline for c in CAMS) and not self.nas_online   # noqa: E731
        ready = self.s.due(now, lambda c: c in self.offline, lambda c: False, network_of=net_of, network_out=out)
        self.s.mark_sent(ready, now)
        return ready


def run(world, off_at, on_at, until=4200):
    sent = []
    for step in range(0, until, 30):
        now = T0 + step
        for c in CAMS:
            if c not in world.offline and off_at[c] <= step < on_at[c]:
                world.change(c, False, now)
            elif c in world.offline and step >= on_at[c]:
                world.change(c, True, now)
        ready = world.due(now)
        if ready:
            sent.append((step, ready))
    return sent


# 1) a network behind the router: all its cards in the same ping round
sent = run(World(), {c: 0 for c in CAMS}, {c: 3600 for c in CAMS})
kinds = [[e["kind"] for e in r] for _, r in sent]
assert kinds == [["net_down"], ["net_back"]], kinds
down, back = sent[0][1][0], sent[1][1][0]
assert sent[0][0] == 300 and down["params"]["count"] == 8 and down["params"]["network"] == "Cameras", (sent[0][0], down["params"])
assert back["params"]["count"] == 8 and back["params"]["away_s"] == 3600, back["params"]
assert ha_notify.lines([back], "en") == ["Cameras: network back, 8 watched devices answer again after 60 min"], ha_notify.lines([back], "en")

# 2) the main network: the cards go offline over three cycles and come back over two; still one message each way
sent = run(World(), {c: 30 * (i % 3) for i, c in enumerate(CAMS)}, {c: 3600 + 30 * (i % 2) for i, c in enumerate(CAMS)})
assert [[e["kind"] for e in r] for _, r in sent] == [["net_down"], ["net_back"]], [(t, [e["kind"] for e in r]) for t, r in sent]
assert sent[0][1][0]["params"]["count"] == 8 and sent[1][1][0]["params"]["count"] == 8

# 3) one camera stays away: the others' return waits GROUP_BACK_WAIT_S at most, then says 7; the last one has its own line later
late = next(iter(CAMS))
sent = run(World(), {c: 0 for c in CAMS}, {c: (5000 if c == late else 3600) for c in CAMS}, until=5400)
seq = [(t, [e["kind"] for e in r]) for t, r in sent]
assert seq[0] == (300, ["net_down"]) and seq[1][1] == ["net_back"] and seq[1][0] == 3600 + S.GROUP_BACK_WAIT_S and seq[2][1] == ["back"], seq
assert sent[1][1][0]["params"]["count"] == 7

# 4) the network is down only in part (the NAS on the same network answers): one line per camera, as before
sent = run(World(with_nas_online=True), {c: 0 for c in CAMS}, {c: 3600 for c in CAMS})
assert [len(r) for _, r in sent] == [8, 8] and all(e["kind"] in ("down", "back") for _, r in sent for e in r)

# 5) a restart while the network is down: the grouped downs give a grouped back
w = World()
for c in CAMS:
    w.change(c, False, T0)
assert [e["kind"] for e in w.due(T0 + 300)] == ["net_down"]
w.s = S.Sentinel.from_json(w.s.to_json())
for c in CAMS:
    w.change(c, True, T0 + 1800)
assert [e["kind"] for e in w.due(T0 + 1800)] == ["net_back"]

# 6) what the person reads, and the events of Home Assistant (one per device, as before)
w = World()
for c in CAMS:
    w.change(c, False, T0)
ready = w.due(T0 + 300)
text = ha_notify.lines(ready, "en")
assert text == ["Cameras: network unreachable, 8 watched devices are not answering"], text
assert ha_notify.lines(ready, "it") == ["Cameras: rete irraggiungibile, 8 dispositivi seguiti non rispondono"], ha_notify.lines(ready, "it")
cmds = ha_notify.commands(ready, True, "notify.phone", "en")
fired = [c for c in cmds if c["type"] == "fire_event"]
assert len(fired) == 8 and {c["event_type"] for c in fired} == {"vedetta_device_down"} and {c["event_data"]["card"] for c in fired} == set(CAMS)
notes = [c for c in cmds if c["type"] == "call_service"]
assert len(notes) == 1 and notes[0]["service_data"]["message"] == text[0], notes
# Czech and Russian plurals: 3 is "few"
three = [{**ready[0], "params": {**ready[0]["params"], "count": 3}}]
assert ha_notify.lines(three, "cs") == ["Cameras: síť nedostupná, 3 sledovaná zařízení neodpovídají"], ha_notify.lines(three, "cs")
assert ha_notify.lines(three, "ru") == ["Cameras: сеть недоступна, 3 отслеживаемых устройства не отвечают"], ha_notify.lines(three, "ru")
# 7) the real link: which network a card is in (the main one here) and whether all its cards are offline
from app import netutil, sentinel_view  # noqa: E402
netutil.last_network = "10.0.30.0/24"
devices = {c: {"ip": c, "online": False} for c in CAMS}
devices[NAS] = {"ip": NAS, "online": True}
devices["far"] = {"ip": "172.16.5.5", "online": False}
network_of, network_out = sentinel_view._networks(devices)
net = network_of(next(iter(CAMS)))
assert net is not None and net[1] == "10.0.30.0/24" and network_of("far") is None, (net, network_of("far"))
assert network_out(net[0]) is False                       # the NAS answers: the network is not down
devices[NAS]["online"] = False
assert sentinel_view._networks(devices)[1](net[0]) is True
netutil.last_network = None
assert sentinel_view._networks(devices) == (None, None)
print("ALL OK")
