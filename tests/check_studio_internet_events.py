# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The Studio also shows the question Vedetta sends out through the router for the public address (scan/internet.py, one DNS query to
OpenDNS): every home has it, VLANs or not. One event per query, with the time it was sent and the time of its answer, or "timeout" when
none came; the result of the query does not change with the Studio on or off; nothing is recorded while the Studio is off.
python tools/run_test.py check_studio_internet_events.py"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import studio_events  # noqa: E402
from app.scan import internet  # noqa: E402

failed = 0


def check(cond, msg):
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    if not cond:
        failed += 1


switch = {"on": True}
studio_events.use_setting(lambda: switch["on"])


class _Transport:
    def __init__(self, proto, reply):
        self.proto, self.reply = proto, reply

    def sendto(self, data):
        qid = int.from_bytes(data[:2], "big")
        if self.reply:
            asyncio.get_running_loop().call_later(0.02, self.proto.data.set_result, self.reply(qid))

    def close(self):
        pass


def _fake_loop(reply):
    loop = asyncio.get_running_loop()

    async def endpoint(factory, remote_addr=None):
        proto = factory()
        return _Transport(proto, reply), proto
    loop.create_datagram_endpoint = endpoint


async def ask(reply):
    _fake_loop(reply)
    return await internet._ask("myip.opendns.com", 1, lambda data, qid: "203.0.113.7" if data else None, 0.3)


def first_internet():
    return [e for e in studio_events.since(0) if e["kind"] == "internet"]


studio_events.clear()
got = asyncio.run(ask(lambda qid: b"answer"))
ev = first_internet()
check(got == "203.0.113.7", "the query still gives its answer: %r" % got)
check(len(ev) == 1 and ev[0]["result"] == "answered" and ev[0]["ip"] == internet.OPENDNS and ev[0]["end"] >= ev[0]["ts"] and ev[0]["ms"] is not None,
      "an answered query is one event out of the house, with its send and answer times: %r" % ev)

studio_events.clear()
got = asyncio.run(ask(None))
ev = first_internet()
check(got is None, "no answer: the query gives nothing, as before")
check(len(ev) == 1 and ev[0]["result"] == "timeout" and ev[0]["ms"] is None and ev[0]["end"] - ev[0]["ts"] >= 0.25,
      "a query without answer is one event with timeout, ended when Vedetta gave up: %r" % ev)

switch["on"] = False
studio_events._cache["at"] = 0.0       # the setting is read again at once
studio_events.clear()
asyncio.run(ask(lambda qid: b"answer"))
check(first_internet() == [], "Studio off: nothing recorded")

print("FAILED: %d" % failed if failed else "ALL OK")
sys.exit(1 if failed else 0)
