# Roadmap

What is built, release by release, and what is planned.

[← Back to the README](../README.md)

**Now: version 1.3.2 · Plancia**, released in December 2026. **34 planned**. Something you need sooner? [Open an issue](https://github.com/Sived80/vedetta/issues/new/choose) and say which: it moves it up.

## Release by release

| Version | Date | What came with it |
|---|---|---|
| **1.3.2 · Plancia** | 24 Dec | The *Vedetta cards* app starts again on Home Assistant OS (#145) |
| **1.3.1 · Plancia** | 24 Dec | A separate small app, *Vedetta cards*, installs the dashboard cards (Vedetta itself no longer writes to the Home Assistant configuration) · error messages in your language · a gentler search for cameras · a router answering for another address is not a device (#95) · fewer devices without a type · families fold in the tile view · Docker: optional `SameSite=None` cookie for a frame of another site |
| **1.3.0 · Plancia** | 20 Dec | Vedetta on your dashboard: two cards, no Marketplace · follows the theme of Home Assistant · one alert when a whole network goes down · quiet time for a watched device · laptops and phones in Wi-Fi power saving stay online · devices behind a repeater that lends its MAC · log in English · Docker: cards and tools set up from the compose file |
| **1.2.3 · Sestante** | 12 Dec | Scans again on new Home Assistant installations (Supervisor 2026.12 no longer gives NET_RAW by default) |
| **1.2.2 · Sestante** | 11 Dec | Quieter: a "Don't touch" switch on every card · battery devices no longer timed every cycle · "Add all" saves as it goes · up to 16 networks · Docker `latest` tag |
| **1.2.1 · Sestante** | 6 Dec | Every text in your language: the Detailed log and the clues in Flows (#107) |
| **1.2.0 · Sestante** | 6 Dec | Flows (beta): watch Vedetta work, live, with a radar of your networks and the flow behind each type · a note on every device · your own web address for a device · "probably an old MAC of" a card · filters for flagged and to-analyse devices and by brand · phones saving battery stay online · appearances for devices offline most of the time |
| **1.1.3 · Approdo** | 5 Dec | A card follows the MAC of its device, not its address (#97) · two devices with one name keep two cards · Restore gives an ignored card back as it was · a name you save stays yours · Vedetta asks before you lose Home Assistant data · one list by IP address · the device kind chosen by hand · Remove device, and the card comes back with its device |
| **1.1.2 · Approdo** | 3 Dec | An eye for "Under analysis" · the deep search counts only what it may touch · a VPN address is not a second router · a device on cable and Wi-Fi keeps one MAC · fewer wrong types |
| **1.1.1 · Approdo** | 29 Nov | Russian · a short menu, general settings in one window (#83) · MAC on the cards · 3D printers as a subgroup of their own · the device type and maker from nmap · a device behind a repeater that rewrites its MAC stays one device · a password change closes every session · limits for mDNS · security rating 7 in Home Assistant (no extra privilege, an AppArmor profile) · tool versions in the Docker log |
| **1.1.0 · Approdo** | 28 Nov | Vedetta in Docker for Home Assistant Container, with a login of its own · groups as Home Assistant sees them, families inside *Smart home*, an order you choose · the type from Home Assistant's entities · the name tells the purpose · gateways in the network group · GPL-3.0 |
| **1.0.3 · Orizzonte** | 26 Nov | Ready-made blueprints · brand, type and reason in the events · a finer `kind` for each device · sleeping phones stay home · ventilation, air quality and fitness types · *Add all* always ends |
| **1.0.2 · Orizzonte** | 24 Nov | French · phones keep their MAC · fewer false "offline" · Home Assistant on a /32 address · faster export |
| **1.0.1 · Orizzonte** | 21 Nov | One tile per network · one machine on several networks recognised by its certificate · a clearer network panel behind the router · Nmap and arp-scan installed at start · safer inside |
| **1.0.0 · Orizzonte** | 20 Nov | Networks behind the router (VLANs), pinged every 15 minutes · alerts on your phone when a device goes away and when it is back · 30 days of memory per device, the last 12 hours at a glance, the device list as CSV or JSON · a card follows its device by its MAC · one machine on two networks, side by side · *Scan network* lists every device without a card (#35) |
| **0.13.2 · Bussola** | 13 Nov | The page opens behind a reverse proxy (issue #48) |
| **0.13.1 · Bussola** | 8 Nov | Scan network works on large networks (/8, /16) · no borrowed presence from the router's MAC · a change of network followed within a minute, without a restart · fewer packets |
| **0.13.0 · Ascolto** | 7 Nov | Devices silent to a broadcast count as present · ignored devices left alone by the DNS check · no brands borrowed from an integration's placeholder model · mDNS services announced later are seen · clearer first steps with an empty list |
| **0.12.0 · Sigillo** | 5 Nov | Signed images built by GitHub, checkable by anyone · a Cameras group, handled gently · no fixed port · the devices shared with Home Assistant are visible, and the learned ones easy to remove · fewer false double NAT warnings and wrong names · a stricter page |
| **0.11.0 · Polso** | 4 Nov | The network doctor for everyone: duplicate addresses, restarts that repeat, devices that drop together, a slower gateway · networks wider than a /24 shown as they are · the hour of the nightly maintenance is yours · only Home Assistant can open the app |
| **0.10.0 · Ponte** | 30 Oct | Devices on other networks, seen through Home Assistant and never probed · fewer wrong names on cards · the right message after sharing with Home Assistant · a quicker plain export |
| **0.9.0 · Sintonia** | 26 Oct | German (first translation) · a card no longer stays online on someone else's address · a steadier Network card and no scroll bars drawn · gentler scans of slow devices and fewer false port alerts · a first network health check, quiet and visible only in the debug mode |
| **0.8.0 · Vetrina** | 18 Oct | The Network card redrawn in the Home Assistant style · devices found open inside it · a tidier device card · groups that fold · a red dot when an update is ready · three switches for what reaches the Internet · a simpler Configuration tab |
| **0.7.1 · Calibro** | 16 Oct | Aligned buttons on the card of the devices found · a diagnostic bundle with the state of the analysis · safer notes and reports · an IP address sensor for shared devices |
| **0.7.0 · Lente** | 13 Oct | A lens on what it cannot name with confidence (read-only) · fewer wrong guesses (maker names that are also words, service names read as names, UniFi and MikroTik clients) · stricter checks before asking a device anything · the share button waits for MQTT · rebuilt in small modules |
| **0.6.0 – 0.6.3** | 9–11 Oct | Czech translation and a language per person (Babele) · an export that hides more (Velo) · lighter checks on a normal network (Respiro) · nothing sent to printing ports (Sordina) |
| **0.5.0 · Telaio** | 8 Oct | *Search methods* as three tabs with panels by risk · *Ignored devices* redone, with *Restore* and *Forget* on a 5-second countdown, and *Restore all* / *Forget all* · guided typing of MAC and IP addresses · a one-time invitation to star the project · a note when two different devices answer at one address · speed buttons with their times and the version in the menu · tidier code, and saves that can no longer arrive out of order |
| **0.4.4 – 0.4.7** | 7 Oct | New export window · flag a device for the report · new card for the devices found · better groups for devices Home Assistant knows · external links only where a page answers |
| **0.4.0 – 0.4.3** | 6 Oct | Certainty bars with the evidence · badge for devices never searched in depth · phones with private MAC addresses · fixes from real exports (Chromebook, Fairphone, Sky, Echo) · best name wins |
| **0.3.7 – 0.3.9** | 6 Oct | Export for analysis: masked, encrypted, safe to attach to a public issue |
| **0.3.0 – 0.3.5** | 5 Oct | Recognition by clue families and a debug view · open source on GitHub · deep search · pause bar · response time through ARP · 58 brand logos |
| **0.2.0 – 0.2.1** | 5 Oct | Names and areas from the Home Assistant registry · sharing through MQTT · sleeping phones keep their name |
| **0.1.0** | 2 Oct | First release: a Home Assistant app with its own sidebar panel |

## Planned

A ☐ is an idea with a place, not a promise of a date: Vedetta is a one-person, spare-time project. Ordered by theme, not by priority.

<details>
<summary><b>🛡️ New devices and safety</b> · 10 · passive, no credential tests, nothing leaves your network</summary>

- ☐ Radar of new devices: "3 new since your last visit" with *it's mine / ignore*
- ☐ Clear-text services (telnet, FTP, SMB1) with severity per port
- ☐ Passive anomalies: second DHCP server, MAC that changes IP
- ☐ IP changes over time
- ☐ Every alert says why, what to do, and has *this is normal for me*
- ☐ Network health indicator with a public, explained formula
- ☐ TLS certificates close to expiry (self-signed shown as information only)
- ☐ UPnP / IGD: which devices have ports open to the Internet
- ☐ One MAC answering for many addresses (a repeater that clones it): say so as a network role
- ☐ A ceiling on the checks that run at once, for very large inventories

</details>

<details>
<summary><b>🕰️ History</b> · 5</summary>

- ☐ Event timeline (arrivals, departures, IP and port changes)
- ☐ Before/after comparison between two scans
- ☐ Time machine: snapshots and differences
- ☐ 90-bar status strips with latency sparklines
- ☐ Presence heatmap (7×24), local and opt-in only

</details>

<details>
<summary><b>📡 New local data sources</b> · 4</summary>

- ☐ Extended Home Assistant registry data (Zigbee, Matter, BLE: model, firmware, repeater, signal)
- ☐ Extended mDNS: IPP printers (model, toner), device info, HomeKit category, Matter/Thread
- ☐ Light labels: SSH/FTP/SMTP banners, favicon hash, ONVIF firmware and serial
- ☐ Passive listeners: LLDP, NetBIOS, WS-Discovery, IPv6 (NDP/DHCPv6)

</details>

<details>
<summary><b>🏠 Home Assistant</b> · 4</summary>

- ☐ More aggregate sensors (new today, unknown)
- ☐ Weekly digest notification
- ☐ "This device is also in HA as …" on the card
- ☐ Repairs and a custom integration *(later)*

</details>

<details>
<summary><b>🖼️ Views</b> · 3</summary>

- ☐ Per-room view from Home Assistant areas
- ☐ Topology map with certain links only *(later)*
- ☐ Screenshot mode (masks MAC and IP) and a first-run screen

</details>

<details>
<summary><b>🐳 Docker</b> · 1</summary>

- ☐ A read-only API token for scripts (#80)

</details>

<details>
<summary><b>💡 Original ideas</b> · 7</summary>

- ☐ Inventory export as Markdown
- ☐ Apply a choice to similar devices (same name pattern, MAC prefix and ports)
- ☐ Device identity card: first/last seen, notes, room, warranty
- ☐ "Ask Vedetta" with fixed Assist sentences, no language model
- ☐ "If this repeater drops, who disappears?"
- ☐ Offline, shareable signature packs *(later)*
- ☐ A card per MAC, for devices that take turns at one address (a console and a laptop) *(later)*

</details>
