# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Sentinel: which changes of the network become a message for the person, and when. Pure: it is handed what happened (a new device,
a card going offline or coming back) and the time, and it says what to send now; sending and saving are the caller's.

Every change is an EVENT with a state: "pending" (still being judged), "sent", or "suppressed" with a reason. Nothing is sent the
moment it happens: once per cycle `due` gathers what is ready, so one cycle gives at most one message, in sections.

The rules (the person sees few alarms, and none of them false):
  - new device: ready at once;
  - down: only for a card the person watches ("tell me if it disappears"). The event is born at the first cycle the card is offline
    and is ready only when the card is STILL offline after `down_delay_s` (plus `sleep_s` for a card that may sleep: a phone, a
    tablet: "sleeping" before "down"). A card that comes back before that never gives a "down" (suppressed: returned);
  - back: only after a "down" that was really SENT; never after one that was suppressed (otherwise "back" would be the first and
    only thing the person hears of an absence they were never told about);
  - flapping: a card with at least `flap_count` changes in `flap_window_s` is "unstable": its "down" waits longer, `unstable_wait_s`
    of absence in a row (and is suppressed if it comes back meanwhile), so a flaky Wi-Fi device does not send a message every few
    minutes, and one that then really goes away is still told (the user, 17/11: it waited up to an hour);
  - silence: a card the person silenced for N hours sends nothing until then (its events are suppressed: silenced);
  - quiet time (1.3, quiet.py: a pause or a fixed window chosen on the card): its "down" is not sent while the card is quiet and is not lost: it
    waits, and goes out if the card is still away `down_delay_s` after the quiet ended (a card back meanwhile gives nothing);
  - one "down" per absence: a second "offline" without an "online" between them adds nothing;
  - a whole network down (1.3): when the caller says that every card of a network is offline, the watched "down" of that network (the
    ready ones and those still waiting) become ONE "network down" with how many; their "back" are gathered into one "network back"
    (it waits up to GROUP_BACK_WAIT_S for the late ones; a card back later has its own line). One watched card keeps its own line.
The state is plain JSON (to_json / from_json), so it survives a restart: a "down" that was sent before the restart still gives its
"back" after."""
from dataclasses import dataclass

NEW, DOWN, BACK = "new", "down", "back"
NET_DOWN, NET_BACK = "net_down", "net_back"     # a whole network: one message for its watched cards (their own events stay, "group")
PENDING, SENT, SUPPRESSED = "pending", "sent", "suppressed"
OPEN_DOWN_MAX_S = 90 * 86400    # a sent "down" waits for its "back" this long at most (the card may have been deleted while away), as long as the history
KEEP_DONE_S = 7 * 86400          # finished events are kept a week (the page can show them), then dropped
MAX_EVENTS = 2000                # and never more than this many, the oldest finished ones go first
GROUP_BACK_WAIT_S = 300.0        # a "network back" waits this long at most for the cards of the network still away
GROUP_MIN = 2                    # a network down speaks for at least this many watched cards (one card: its own line)


@dataclass(frozen=True)
class Rules:
    down_delay_s: float = 300.0       # a watched card is "down" only after 5 minutes offline
    sleep_s: float = 300.0            # a card that may sleep (a phone) is "sleeping" 5 minutes more: 10 in all (the user, 17/11: 35 was too late)
    flap_count: int = 3               # at least 3 changes ...
    flap_window_s: float = 3600.0     # ... in one hour: unstable
    unstable_wait_s: float = 900.0    # an unstable card is "down" after 15 minutes of absence in a row (never less than its usual wait)


DEFAULT_RULES = Rules()


class Sentinel:
    def __init__(self, rules: Rules = DEFAULT_RULES):
        self.rules = rules
        self.events: list[dict] = []          # {"id", "kind", "card", "at", "state", "reason"?, "params"}
        self.changes: dict[str, list] = {}    # card -> times of its last online/offline changes (for flapping)
        self.sent_at: dict[str, float] = {}   # card -> time of the last message that spoke of it (for the silence)
        self.silenced: dict[str, float] = {}  # card -> silent until this time
        self._seq = 0

    # ---- what happened ----
    def new_device(self, card: str, now: float, **params) -> None:
        """A device never seen before (one per MAC: the caller already warns once)."""
        self._add(NEW, card, now, params)

    def presence(self, card: str, online: bool, now: float, *, watched: bool, **params) -> None:
        """A card changed between online and offline (the caller passes only real changes, after its tolerance to missed checks)."""
        self._note_change(card, now)
        open_down = self._open_down(card)
        if not online:
            if watched and open_down is None:
                self._add(DOWN, card, now, params)
            return
        if open_down is None:
            return
        if open_down["state"] == PENDING:
            self._finish(open_down, now, SUPPRESSED, "returned")
        elif open_down["state"] == SENT and watched:
            self._add(BACK, card, now, {**params, "away_s": round(now - open_down["at"])})
            if open_down.get("group"):
                self.events[-1]["group"] = open_down["group"]      # its return is told with the others of its network
        open_down["closed"] = True                     # this absence is over: the next "offline" is a new one

    def silence(self, card: str, until: float) -> None:
        self.silenced[card] = until

    # ---- what to send ----
    def due(self, now: float, still_offline, may_sleep, still_watched=lambda card: True, network_of=None, network_out=None,
            quiet=lambda card: False) -> list[dict]:
        """The events ready to be sent now, oldest first; the ones that can never be sent are suppressed here. `still_offline(card)`,
        `may_sleep(card)` and `still_watched(card)` are asked of the caller (the live state of the card, its category, its bell: a "down"
        whose bell was switched off, or whose card was deleted, while it waited is never sent). `network_of(card)` gives (id, name) of the
        network of the card or None, `network_out(id)` whether every card of it is offline: then its downs and backs are grouped.
        `quiet(card)`: the card is in its quiet time now (its down waits)."""
        ready = []
        for ev in self.events:
            if ev["state"] != PENDING:
                continue
            verdict = self._judge(ev, now, still_offline, may_sleep, still_watched, quiet)
            if verdict is True:
                ready.append(ev)
            elif verdict:
                self._finish(ev, now, SUPPRESSED, verdict)
        if network_of is None:
            return ready
        ready = self._group_downs(ready, now, lambda c: still_offline(c) and not quiet(c), still_watched, network_of, network_out or (lambda net: False))
        return ready + self._group_backs(now)

    # ---- a whole network ----
    def _group_downs(self, ready, now, still_offline, still_watched, network_of, network_out) -> list[dict]:
        """The ready downs of a network that is out, with its downs still waiting, become one NET_DOWN (their own events are sent with it)."""
        for net, downs in self._downs_by_network(ready, network_of, network_out).items():
            downs += [ev for ev in self.events if ev not in downs and self._waiting_down(ev, now, still_offline, still_watched)
                      and network_of(ev["card"]) == net]
            if len(downs) >= GROUP_MIN:
                ready = [ev for ev in ready if ev not in downs] + [self._grouped(NET_DOWN, net, downs, now, {})]
        return ready

    @staticmethod
    def _downs_by_network(ready, network_of, network_out) -> dict:
        """The ready downs of the networks that are out, by network."""
        nets = {}
        for ev in (e for e in ready if e["kind"] == DOWN):
            net = network_of(ev["card"])
            if net and network_out(net[0]):
                nets.setdefault(net, []).append(ev)
        return nets

    def _waiting_down(self, ev, now, still_offline, still_watched) -> bool:
        card = ev["card"]
        return ev["kind"] == DOWN and ev["state"] == PENDING and still_offline(card) and still_watched(card) and self.silenced.get(card, 0) <= now

    def _group_backs(self, now: float) -> list[dict]:
        """The backs of a grouped network: one NET_BACK when all its cards are back, or GROUP_BACK_WAIT_S after the first (one alone: its line)."""
        out = []
        for net_ev in (e for e in self.events if e["kind"] == NET_DOWN and not e.get("back_done")):
            backs = self._held_backs(net_ev["id"])
            if backs and self._backs_complete(net_ev, backs, now):
                out.append(self._close_group(net_ev, backs, now))
        return out

    def _held_backs(self, group_id) -> list[dict]:
        return [e for e in self.events if e["kind"] == BACK and e["state"] == PENDING and e.get("group") == group_id]

    @staticmethod
    def _backs_complete(net_ev: dict, backs: list[dict], now: float) -> bool:
        """Every card of the network is back, or the first came back GROUP_BACK_WAIT_S ago (the others are late: their own lines)."""
        if {e["card"] for e in backs} >= set(net_ev["params"].get("cards") or ()):
            return True
        return now - min(e["at"] for e in backs) >= GROUP_BACK_WAIT_S

    def _close_group(self, net_ev: dict, backs: list[dict], now: float) -> dict:
        net_ev["back_done"] = True
        if len(backs) < GROUP_MIN:
            return backs[0]
        net = (net_ev["params"].get("net"), net_ev["params"].get("network"))
        return self._grouped(NET_BACK, net, backs, now, {"away_s": max((e["params"].get("away_s") or 0) for e in backs)})

    def _grouped(self, kind: str, net: tuple, members: list[dict], now: float, extra: dict) -> dict:
        """One event for the network; its members are sent with it (their cards, labels and facts go along for the events of Home Assistant)."""
        self._add(kind, "net:" + str(net[0]), now, {"net": net[0], "network": net[1], "count": len(members),
                                                 "cards": [e["card"] for e in members], **extra})
        group = self.events[-1]
        group["members"] = [{"kind": e["kind"], "card": e["card"], "params": e.get("params") or {}} for e in members]
        for ev in members:
            self._finish(ev, now, SENT)
            ev["group"] = group["id"] if kind == NET_DOWN else ev.get("group")
            self.sent_at[ev["card"]] = now
        return group

    def mark_sent(self, events: list[dict], now: float) -> None:
        for ev in events:
            self._finish(ev, now, SENT)
            self.sent_at[ev["card"]] = now

    def forget_gone(self, present, now: float) -> None:
        """The "down" events of cards that no longer exist (deleted or ignored while away) are closed: a card id is its address, and a new card at
        the same address must not inherit them (18/11 review 3). One still pending is suppressed with the reason "removed"."""
        for ev in self.events:
            if ev["kind"] != DOWN or ev["card"] in present or ev.get("closed") or ev["state"] == SUPPRESSED:
                continue
            if ev["state"] == PENDING:
                self._finish(ev, now, SUPPRESSED, "removed")
            ev["closed"] = True

    def unstable(self, card: str, now: float) -> bool:
        recent = [t for t in self.changes.get(card, ()) if now - t <= self.rules.flap_window_s]
        return len(recent) >= self.rules.flap_count

    def prune(self, now: float) -> None:
        """Drops finished events older than a week, and the oldest finished ones beyond MAX_EVENTS; old change times, silences and message times. A "down"
        that was sent and whose absence is still open is never dropped: its "back" needs it, however long the device stays away (18/11 review)."""
        self.events = [e for e in self.events if _kept(e, now) or now - e.get("done_at", e["at"]) <= KEEP_DONE_S]
        self._drop_oldest(now)
        self._prune_times(now)

    def _drop_oldest(self, now: float) -> None:
        """The oldest finished events beyond MAX_EVENTS."""
        while len(self.events) > MAX_EVENTS and any(not _kept(e, now) for e in self.events):
            self.events.remove(next(e for e in self.events if not _kept(e, now)))

    def _prune_times(self, now: float) -> None:
        """Old change times, the silences that ended, and the times of messages older than a week (one key per card ever spoken of: it must
        not grow for ever)."""
        self.changes = {c: kept for c, ts in self.changes.items() if (kept := [t for t in ts if now - t <= self.rules.flap_window_s])}
        self.silenced = {c: t for c, t in self.silenced.items() if t > now}
        self.sent_at = {c: t for c, t in self.sent_at.items() if now - t <= KEEP_DONE_S}

    # ---- the rules ----
    def _judge(self, ev: dict, now: float, still_offline, may_sleep, still_watched, quiet=lambda card: False):
        """True = send now; False = not yet; a string = never (the reason it is suppressed)."""
        card = ev["card"]
        if self.silenced.get(card, 0) > now:
            return "silenced"
        if ev["kind"] == BACK and ev.get("group"):
            return self._group_closed(ev["group"])           # the backs of a grouped network are gathered by _group_backs
        if ev["kind"] != DOWN:
            return True
        if not still_watched(card):
            return "unwatched"
        if not still_offline(card):
            return "returned"
        if quiet(card):
            ev["quiet"] = True
            return False
        if ev.pop("quiet", False):
            ev["quiet_end"] = now                           # the first moment out of the quiet: the delay starts again from here
        return now - max(ev["at"], ev.get("quiet_end", 0)) >= self._wait(card, now, may_sleep)

    def _wait(self, card: str, now: float, may_sleep) -> float:
        """How long a card must be away before its "down": the usual delay, more for a card that may sleep, at least unstable_wait_s if unstable."""
        wait = self.rules.down_delay_s + (self.rules.sleep_s if may_sleep(card) else 0)
        return max(wait, self.rules.unstable_wait_s) if self.unstable(card, now) else wait

    def _group_closed(self, group_id) -> bool:
        net_ev = next((e for e in self.events if e["id"] == group_id and e["kind"] == NET_DOWN), None)
        return net_ev is None or bool(net_ev.get("back_done"))

    def _open_down(self, card: str) -> dict | None:
        """The "down" of the current absence of the card (pending or sent), if any."""
        for ev in reversed(self.events):
            if ev["card"] == card and ev["kind"] == DOWN:
                return None if ev.get("closed") or ev["state"] == SUPPRESSED else ev
        return None

    def _note_change(self, card: str, now: float) -> None:
        self.changes.setdefault(card, []).append(now)

    def _add(self, kind: str, card: str, now: float, params: dict) -> None:
        self._seq += 1
        self.events.append({"id": self._seq, "kind": kind, "card": card, "at": now, "state": PENDING, "params": dict(params)})

    @staticmethod
    def _finish(ev: dict, now: float, state: str, reason: str | None = None) -> None:
        ev["state"] = state
        ev["done_at"] = now
        if reason:
            ev["reason"] = reason

    # ---- saving ----
    def to_json(self) -> dict:
        return {"events": self.events, "changes": self.changes, "sent_at": self.sent_at, "silenced": self.silenced, "seq": self._seq}

    @classmethod
    def from_json(cls, data, rules: Rules = DEFAULT_RULES) -> "Sentinel":
        """From a saved state; anything malformed starts empty (a lost queue of alerts is better than a wrong one)."""
        s = cls(rules)
        if not isinstance(data, dict):
            return s
        try:
            s.events = _saved_events(data)
            s.changes = {str(c): [float(t) for t in ts] for c, ts in (data.get("changes") or {}).items()}
            s.sent_at = _times(data, "sent_at")
            s.silenced = _times(data, "silenced")
            s._seq = max([int(data.get("seq") or 0), *(int(e["id"]) for e in s.events)])
        except (TypeError, ValueError, AttributeError):
            return cls(rules)
        return s


def _saved_events(data: dict) -> list[dict]:
    """The saved events that have every field a rule reads; the others are dropped."""
    return [e for e in data.get("events") or [] if isinstance(e, dict) and {"id", "kind", "card", "at", "state"} <= e.keys()]


def _times(data: dict, key: str) -> dict[str, float]:
    """A saved {card: time}; a malformed one raises (from_json then starts empty)."""
    return {str(c): float(t) for c, t in (data.get(key) or {}).items()}


def _kept(ev: dict, now: float) -> bool:
    """An event prune() never drops: one still being judged, or a "down" that was sent and not yet closed by its "back" (up to OPEN_DOWN_MAX_S:
    a card deleted while away never closes its "down")."""
    open_down = ev["kind"] == DOWN and ev["state"] == SENT and not ev.get("closed") and now - ev.get("done_at", ev["at"]) <= OPEN_DOWN_MAX_S
    return ev["state"] == PENDING or open_down
