# How Vedetta works

What Vedetta is, what it does and how its search methods work. How it decides what a device is: [Recognition](RECOGNITION.md).

[← Back to the README](../README.md)

## Meet Vedetta

Your router lists *“android-7f3a…”* and *“Unknown device”*. Other scanners show a brand and no reason. Home Assistant knows the
devices **you** set up, not the rest of your network.

**Vedetta is the lookout of your LAN.** It finds every device, works out *what it is* from many weak clues, and **tells you why**. A name from a title page, a brand from a DHCP fingerprint, a PlayStation spotted
by the class it announces: every conclusion carries its evidence, and anything you set by hand is never overwritten.

Looking for a **network scanner for Home Assistant** that says *what* each device is, not just that it is online?
Vedetta is a Home Assistant **app** (not a custom integration): install it from the App store, no YAML, no cloud. It
works as a local **device discovery and identification** tool with presence and latency history, and it can share the
devices you choose with Home Assistant through MQTT.

It lives inside Home Assistant as an app (sidebar panel via ingress), reads Home Assistant’s own registry to learn the
names and rooms you already chose, and publishes back **only what you decide to share**.

> [!IMPORTANT]
> **Local-only.** No cloud, no accounts, no telemetry. See [Privacy & safety](PRIVACY.md).

## Features

| | |
|---|---|
| 🔭 **Three levels of search** | A light **ARP sweep** that only lists addresses; an **associative** scan of the devices you pick; a **deep** rescan (also nightly) with all ports and service detection, on everything or only on the devices not analysed in depth yet. Each method shows its risk with a colored dot — 🟢 non-intrusive, 🟠 intrusive, 🔴 risky — and you choose which ones run. |
| 🧠 **Real recognition** | Name, brand, model and category from many independent sources, fused by family so one fact is never counted twice. Ambiguous? It stays in *Other* instead of guessing. |
| 👁️ **It says when it is not sure** | A card Vedetta cannot name with confidence gets an **eye** on its icon (a **clock** while it settles, a **question mark** after a week). The words are in the open card, beside online/offline. It changes nothing by itself and sends nothing to the device. |
| ⚙️ **Flows** *(beta)* | A card above the log on the home page, three tiles to one full-screen window: **Radar** draws one sector per network or VLAN with the exchanges going out and coming back; **Flow** shows where each device's type comes from (Vedetta, the announcements on the network, Home Assistant) and the points behind it; **Live** lists every question Vedetta asks (ping, ARP round, port scan, page title) and every announcement it hears (mDNS, DHCP), with the time of the answer or "no answer". Only real events, kept in memory. On by default; off by default on a computer under the minimum of Home Assistant (2 GB, 2 processors); *General → Organise* turns it on or off. |
| 📝 **Your notes and addresses** | A free note on every device (the room, the connection, the ID on the label), found by the search; your own web address for a device (a reverse proxy, another port) behind its open button. |
| 🔎 **It explains itself** | A **debug view** shows every clue, its weight and where each name and brand came from. |
| 🏠 **Home Assistant aware** | Reads the device registry for names, makers, models, areas and integrations; follows a rename made in HA. |
| 🔔 **Alerts** | Ring the bell on a card: if the device goes away, your phone gets a notification, and another when it is back. Recipients in line, each after its wait; an event in Home Assistant for your automations. |
| 🛡️ **Don't touch** | The shield on a card: Vedetta only watches that device and asks it nothing, no response time, no port, no deep search. For a doorbell or a sensor on battery (each question wakes its radio) or a machine you'd rather leave alone. A fixed device known to run on battery is never timed anyway. |
| 🧭 **Networks behind the router** | Write a VLAN or another subnet in *Networks*: Vedetta pings it every 15 minutes, finds new devices there and reads their ports and model; with SNMP on the router, their MACs too. |
| 📤 **Share on demand** *(optional, needs [MQTT](MQTT.md))* | One button per device: **Share with HA** / **Remove from HA**. Shared devices appear as sub-devices of a single *Vedetta* device — never merged into your real ones. |
| 📱 **Remembers sleeping phones** | A passive Bonjour/DHCP listener remembers names when devices announce them, so a phone that sleeps keeps its name. |
| 📊 **Presence & latency** | Online/offline history (24 h, 7 and 30 days), response time, signal quality, uptime, open ports colored by category. |
| 🧭 **Network roles** | Detects gateway, DHCP and DNS servers, repeaters, access points, double NAT / CGNAT and your public IP. |
| 🛡️ **Careful by design** | Wake-on-LAN only where it makes sense, pause and resume, an ignore list, nothing written to your devices. |
| 🏷️ **Brand logos** | A faint logo of the recognized brand on each card and in the device sheet (in the circle, in list view). Logos ship with the app: no request to the Internet. A brand without a free logo shows none. |
| 🎨 **Home Assistant native look** | Same palette, light/dark, cards or list, six languages (English, Italian, German, Czech, French, Russian), works in the mobile app. |
