# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Watch for MACs never seen on the network: compares what the inventory shows (the ARP view of the cycle and the devices it confirms, 1.0 step
P7: inventory_view) and DHCP with the known ones and warns once for each new one.

Holds the state of that watch (the current set of "new" MACs, the blocks of a large network asked for the first time, the own address).
Sending the events and the alerts is left to the caller through two callbacks, so this module knows nothing about DeviceState."""
import asyncio
from collections.abc import Callable

from . import heard_hold, inventory_view, maclayer, sentinel_view
from .applog import logger
from .networks import registry
from .scan import dhcp
from .storage import blocklist, devices_config, journal, newdevices, removed_cards, settings
from .storage.history import history


def _successors_of(macs: set) -> dict[str, str]:
    """{new MAC: old MAC} of the MACs never seen before that are a private MAC rotated (1.0 step P10, maclayer.successions) or the MAC a
    repeater gave a known device (maclayer.translations, discussion #70)."""
    return {**maclayer.translations(history, only=macs), **maclayer.successions(history, only=macs)}


def warn_new(fresh: list[dict], emit_alert: Callable[..., None]) -> None:
    """One alert (or, with the alerts off, one log line) for each new device; the same words for a device behind the router (routedwatch),
    with "MAC -" when the MAC is not known."""
    alerts_on = settings.alerts_enabled()
    for dev in fresh:
        label = newdevices.readable_label(dev)
        ip = dev["ip"] or "-"
        message = f"New device on the network: {label} ({ip}) MAC {dev['mac'] or '-'}"
        if alerts_on:
            emit_alert(message, "alert.new_device", label=label, ip=ip)
            sentinel_view.on_new_device(dev["mac"] or ip, label, ip, dev)
        else:
            logger.info(message)


class NewDeviceWatch:
    def __init__(self, devices: Callable[[], dict], emit: Callable[[dict], None], emit_alert: Callable[..., None], refresh=None) -> None:
        self._devices = devices            # the cards in memory: their MACs are configured ones
        self._emit = emit
        self._emit_alert = emit_alert
        self._refresh_card = refresh
        self.macs: frozenset[str] = frozenset()
        self.baseline_blocks: tuple[str, ...] = ()   # blocks of a large network asked for the first time: the starting point, not new devices
        self.own_ip: str | None = None
        self._lock = asyncio.Lock()

    def set(self, devices: list[dict]) -> None:
        """Stores the list of 'new' devices and emits the event only if the set of MACs has changed (a device behind the router without a
        MAC counts by its address)."""
        macs = frozenset(d["mac"] or d["ip"] for d in devices)
        changed = macs != self.macs
        self.macs = macs
        if changed:
            self._emit(newdevices.event(devices))

    def _configured_macs(self) -> "set[str]":
        """MACs of the cards in memory: they are configured devices, not new ones."""
        return {m for m in (newdevices.normalize_mac(d.get("mac")) for d in self._devices().values()) if m}

    async def _skip_ips(self) -> "set[str]":
        """Addresses left out of the comparison: our own, looked up the first time (a failure of the lookup is not an error)."""
        skip_ips = {self.own_ip} if self.own_ip else set()
        if self.own_ip is None:
            try:
                _, self.own_ip = await registry.main()
                skip_ips = {self.own_ip}
            except Exception:  # noqa: S110  the own address is asked again next cycle
                pass
        return skip_ips

    async def _evaluate(self, arp: dict[str, dict]) -> tuple[list[dict], list[dict]]:
        """(devices to alert, full list of the new ones) after comparing the seen MACs with the known ones."""
        configs = devices_config.load_devices()
        configured_macs = self._configured_macs() | inventory_view.linked_macs(configs)
        skip_ips = await self._skip_ips()
        seen = await asyncio.to_thread(inventory_view.seen_now, arp)      # 1.0 step P7: the inventory, not only the snapshot of this cycle
        observed = newdevices.observed_macs(seen, dhcp.seen, skip_ips)
        heard = {m: o for m, o in heard_hold.sightings(seen).items() if m not in observed and o["ip"] not in skip_ips}   # #125: heard, no ARP
        newdevices.note_heard(set(heard))
        observed.update(heard)
        observed = {m: o for m, o in observed.items()
                    if not blocklist.matches(mac=m, ip=o["ip"], name=o["hostname"])}
        hidden_macs = set()
        refused_macs = set()
        heard = {newdevices.normalize_mac((h or {}).get("mac")) for h in arp.values()} - {None}   # answered now: not only listed by the inventory
        for mac, obs in observed.items():
            await self._return_card(mac, obs, configs, configured_macs, hidden_macs, refused_macs, mac in heard)
        baseline, self.baseline_blocks = self.baseline_blocks, ()
        return await asyncio.to_thread(
            newdevices.evaluate, observed, inventory_view.unlinked_ips(configs), configured_macs, newdevices.own_macs(),
            baseline_blocks=baseline, predecessor=_successors_of, removed_macs=hidden_macs, refused_macs=refused_macs,
        )

    async def _return_card(self, mac: str, obs: dict, configs: list, configured_macs: set, hidden_macs: set, refused_macs: set,
                           heard: bool = True) -> None:
        """Return a saved card at the address seen now; a refused one stays in the new-device list. `heard`: the device answered in this round; one
        the inventory only remembers is no sighting (removed_cards.away would take it for a device that never left)."""
        card = await asyncio.to_thread(removed_cards.find, mac)
        if not card:
            return
        if any(c["id"] == card["id"] for c in configs) or not heard or not await asyncio.to_thread(removed_cards.away, mac):
            hidden_macs.add(mac)       # still on since its card was removed: neither the card nor a new device
            return
        restored = await asyncio.to_thread(devices_config.restore_card, {**card, "ip": obs["ip"]})
        if not restored:
            refused_macs.add(mac)
            return
        await asyncio.to_thread(removed_cards.drop, card["id"])
        journal.add("normal", "journal.returned", icon="undo", name=card.get("name") or obs["ip"], ip=obs["ip"])
        configured_macs.add(mac)
        configured_macs.update(inventory_view.linked_macs([restored]))
        configured_macs.update(m for m in (newdevices.normalize_mac(restored.get("mac")),) if m)
        configs.append(restored)
        if self._refresh_card:
            asyncio.create_task(self._refresh(restored["id"]))

    async def _refresh(self, device_id: str) -> None:
        try:
            await self._refresh_card(device_id)
        except Exception:
            logger.exception("Reading the restored card failed: %s", device_id)

    def _warn_new(self, fresh: list[dict]) -> None:
        warn_new(fresh, self._emit_alert)

    async def check(self, arp: dict[str, dict]) -> None:
        """Compares the seen MACs (ARP already available, no new scan) with the known ones; warns about never-seen ones."""
        async with self._lock:
            try:
                fresh, current = await self._evaluate(arp)
            except Exception:
                logger.exception("New devices check failed")
                return
            self._warn_new(fresh)
            self.set(current)
