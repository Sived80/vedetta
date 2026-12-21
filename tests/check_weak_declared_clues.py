# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Two weak but honest clues must give a type when nothing else speaks, and must lose to every stronger one.

1. The DHCP vendor class of a desktop system ("MSFT 5.0" = Windows; the same classification scan/dhcp.py uses to lower the mobile score) says "a computer".
   It is a weak clue (W_DHCP_DESKTOP): ONVIF, the role of router, a declared printer... win over it. The vendor class of embedded clients ("udhcp", "dhcpcd") is NOT
   counted: busybox is on cameras and plugs. Nothing here is per brand: the standards only.
2. A device that publishes only the Spotify Connect service (_spotify-connect._tcp) is an audio device: what the service says is enough for the minimum, nothing more.
All the devices below are invented."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.ha import ha_data  # noqa: E402
from app.ha import ha_type_evidence as te  # noqa: E402
from app.recognition import roles  # noqa: E402

roles._rt.roles.update(by_ip={"10.9.0.1": {"gateway": "route"}, "10.9.0.2": {"repeater": "upnp"}}, types={})


def dev(ip, **extra):
    return {"ip": ip, "name": ip, "extra": dict(extra)}


def kind_of(device):
    return ha_data.infer_type(device)


# ---- 1. DHCP vendor class of a desktop system
assert kind_of(dev("10.9.0.10", dhcp_class="MSFT 5.0")) == "pc", "Windows vendor class alone: a computer"
assert kind_of(dev("10.9.0.10", dhcp_class="msft 5.0")) == "pc", "the class is read in any case"
assert kind_of(dev("10.9.0.11", dhcp_class="chromeos")) == "pc"
found = [e for e in te.type_evidence(dev("10.9.0.10", dhcp_class="MSFT 5.0")) if e["family"] == "dhcp_class"]
assert len(found) == 1 and found[0]["group"] == "pc" and found[0]["pts"] == te.W_DHCP_DESKTOP, found
assert found[0]["source"] == "DHCP windows", found      # a technical name: the page shows it as it is, like "mDNS ..." and "API ..."
assert te.W_DHCP_DESKTOP < te.W_DECLARED, "weak: below every declared fact"

# not a desktop class: nothing is said
for cls in ("android-dhcp-13", "udhcp 1.31.1", "dhcpcd-9.4.1:Linux-5.10:armv7l", "", None, "acme-0000"):
    assert not [e for e in te.type_evidence(dev("10.9.0.12", dhcp_class=cls)) if e["family"] == "dhcp_class"], cls
    assert kind_of(dev("10.9.0.12", dhcp_class=cls)) == "generic", cls
assert kind_of({"ip": "10.9.0.12", "name": "x"}) == "generic", "no extra at all"

# stronger, opposite clues win over the weak one
camera = dev("10.9.0.20", dhcp_class="MSFT 5.0", onvif_name="CAM")
assert kind_of(camera) == "camera", te.type_scores(camera)
printer = dev("10.9.0.21", dhcp_class="MSFT 5.0", mdns_services="_ipp._tcp")
assert kind_of(printer) == "printer", te.type_scores(printer)
gateway = dev("10.9.0.1", dhcp_class="MSFT 5.0")
assert kind_of(gateway) == "router", te.type_scores(gateway)
repeater = dev("10.9.0.2", dhcp_class="MSFT 5.0")
assert kind_of(repeater) == "router", te.type_scores(repeater)
cast = dev("10.9.0.22", dhcp_class="MSFT 5.0", mdns_services="_googlecast._tcp")
assert kind_of(cast) == "media", te.type_scores(cast)
for strong in (camera, printer, gateway, cast):
    assert te.type_scores(strong).get("pc", 0) == te.W_DHCP_DESKTOP, "the weak clue is still counted, it only loses"

# agreeing clues add up; the same fact is counted once
rdp = dict(dev("10.9.0.23", dhcp_class="MSFT 5.0"), scanned_ports=[{"label": "3389 · ms-wbt-server", "confirmed": True}])
assert te.type_scores(rdp)["pc"] == te.W_DHCP_DESKTOP + te.W_SERVICE, te.type_scores(rdp)
assert te.type_scores(dev("10.9.0.10", dhcp_class="MSFT 5.0"))["pc"] == te.W_DHCP_DESKTOP

# a phone chosen or detected stays a phone (infer_type: is_mobile wins over everything)
assert ha_data.infer_type(dict(dev("10.9.0.24", dhcp_class="MSFT 5.0"), is_mobile=True)) == "phone"

# ---- 2. Spotify Connect alone
spot = dev("10.9.0.30", mdns_services="_spotify-connect._tcp")
assert kind_of(spot) == "audio", te.type_scores(spot)
assert te.type_scores(spot) == {"audio": te.MIN_TYPE_SCORE}, te.type_scores(spot)      # the fallback: the minimum, nothing more
assert te.MIN_TYPE_SCORE < te.W_DECLARED, "weak: below every declared fact"
assert [e["pts"] for e in te.type_evidence(spot)] == [te.MIN_TYPE_SCORE], te.type_evidence(spot)      # one clue shown, not two
spot_spaced = dev("10.9.0.30", mdns_services="_spotify-connect._tcp, ")      # the list is read without spaces
assert kind_of(spot_spaced) == "audio", te.type_scores(spot_spaced)

# stronger clues win over it
assert kind_of(dev("10.9.0.31", mdns_services="_spotify-connect._tcp,_googlecast._tcp")) == "media"
assert kind_of(dev("10.9.0.32", mdns_services="_spotify-connect._tcp", onvif_name="CAM")) == "camera"
assert kind_of(dev("10.9.0.33", mdns_services="_spotify-connect._tcp,_ipp._tcp")) == "printer"
assert kind_of(dev("10.9.0.1", mdns_services="_spotify-connect._tcp")) == "router"
assert kind_of(dev("10.9.0.2", mdns_services="_spotify-connect._tcp")) == "router"
assert kind_of(dev("10.9.0.34", mdns_services="_spotify-connect._tcp,_sonos._tcp")) == "audio"       # the same group: the points add up
assert te.type_scores(dev("10.9.0.34", mdns_services="_spotify-connect._tcp,_sonos._tcp"))["audio"] >= te.W_DECLARED

# a computer that also announces Spotify Connect (the desktop application does) and tells its system stays a computer
desk = dev("10.9.0.35", mdns_services="_spotify-connect._tcp", dhcp_class="MSFT 5.0")
assert kind_of(desk) == "pc", te.type_scores(desk)

# a computer whose name says so (one word of the name: 2 points) and that announces Spotify Connect stays a computer: Spotify is a fallback for when nothing else speaks, it never ties with a clue of the minimum
pc_named = dict(dev("10.9.0.37", mdns_services="_spotify-connect._tcp"), name="PC 2")
assert te.type_scores(pc_named).get("pc") == te.MIN_TYPE_SCORE, te.type_scores(pc_named)
assert kind_of(pc_named) == "pc", te.type_scores(pc_named)
assert kind_of(dict(pc_named, name="PC 2", mdns_services="_spotify-connect._tcp")) == kind_of(dict(pc_named, mdns_services=""))      # the same as without Spotify
# the same for the weak clues that are below the minimum: a general-purpose service next to Spotify is no reason to pick audio (it was "generic" before Spotify counted at all)
both_weak = dev("10.9.0.38", mdns_services="_workstation._tcp,_spotify-connect._tcp")
assert kind_of(both_weak) == "generic", te.type_scores(both_weak)

# a device that publishes the general-purpose services only stays what it was
assert kind_of(dev("10.9.0.36", mdns_services="_workstation._tcp")) == "generic"
print("ALL OK")
