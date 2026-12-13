# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Run INSIDE a client's namespace: announces one Bonjour service with the client's address and answers the questions about it, as a
tablet or a laptop does while it is awake, until it is stopped (`ip netns exec ls-<client> python3 announce_mdns.py <address> <name>
[service type]`). A real mDNS responder (the zeroconf library Vedetta itself uses): the service types are answered too, so a browser
that asks which types exist finds this one."""
import signal
import socket
import sys
import time

from zeroconf import IPVersion, ServiceInfo, Zeroconf


def main(address: str, name: str, stype: str = "_companion-link._tcp.local.") -> None:
    zc = Zeroconf(interfaces=[address], ip_version=IPVersion.V4Only)
    info = ServiceInfo(stype, "%s.%s" % (name, stype), addresses=[socket.inet_aton(address)], port=49152,
                       properties={"rpBA": "00:00:00:00:00:00"}, server="%s.local." % name)
    zc.register_service(info)
    stop = []
    signal.signal(signal.SIGTERM, lambda *_: stop.append(1))
    try:
        while not stop:
            time.sleep(1)
    finally:
        zc.unregister_service(info)
        zc.close()


if __name__ == "__main__":
    main(*sys.argv[1:4])
