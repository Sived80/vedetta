# Changelog

## 1.3.2 · Plancia
The cards app starts again.

- **Vedetta cards starts on Home Assistant OS** (#145): its security profile stopped it at start with "Permission denied", before it could copy the cards. Update the app, press *Start* once, then restart Home Assistant.

**For Docker users:**
- Nothing changes for you. **To update:** write `1.3.2` in the image line, then `docker compose pull && docker compose up -d`.

## 1.3.1 · Plancia
The dashboard cards get an app of their own.

- Error messages for devices, settings and exports now follow the language you selected in Vedetta.
- **The dashboard cards come with a small app of their own, Vedetta cards.** Install or update it, press *Start* once (it does not run at boot and stops by itself), then restart Home Assistant. Only this app can write to the Home Assistant configuration folder; Vedetta itself no longer can.
- **A notice for an old integration:** if the integration in Home Assistant is older than Vedetta, Home Assistant shows one notice (at most once a day) asking to update Vedetta cards. Nothing is sent in Docker.
- The images of Vedetta cards (amd64, aarch64) are built, labelled and attested with every release, like those of Vedetta.
- **A gentler search for cameras:** a device that declares itself a camera (WS-Discovery) while it is still being identified gets the same prudent profile as a known camera, with fewer probes, so a fragile camera is not stressed.
- **A router answering for another address is not a device** (#95): an ARP answer that is only the router's own MAC (proxy ARP, e.g. a VPN client) no longer makes a card online, nor gives it the router's MAC.
- **Fewer devices without a type:** the DHCP class of a Windows, macOS or ChromeOS computer is a weak clue for "computer", and Spotify Connect says "audio" when nothing else says otherwise.
- **Families fold in the tile view:** inside the smart home and printer groups, tap a family title to fold it, like a group. Vedetta remembers it.
- **Updated packages:** FastAPI 0.168.3, uvicorn 0.58.0, OpenTelemetry API 1.46.2, PyYAML 6.0.5 and the CodeQL actions of the code scanning, every package still pinned by hash.

**For Docker users:**
- **Vedetta in a frame of another site** (optional, off by default): `VEDETTA_COOKIE_SAMESITE=none` lets the session cookie work in a frame of Home Assistant on a different site. It needs HTTPS, a Secure cookie and an `https://` address in `VEDETTA_FRAME_ANCESTORS`; otherwise the cookie stays `Lax`. The checks against requests from other sites do not change. Browser limits and an example: DOCKER.md.
- **To update:** write `1.3.1` in the image line, then `docker compose pull && docker compose up -d`.

## 1.3.0 · Plancia
Vedetta on your dashboard.

- **Two cards for your Home Assistant dashboards:** an overview and the radar. The app installs a small integration; after one restart Vedetta appears under *Discovered*, press *Add*. Nothing from the Marketplace (formerly HACS) needed.
- **Follows the theme of Home Assistant** (D#111): a new choice *As Home Assistant*, the default inside Home Assistant. Glass themes show through the cards as on a dashboard.
- **One alert when a whole network goes down:** a VLAN of 8 watched cameras with its router down sends one message, not 8 lines, and one when it is back.
- **Quiet time for a watched device:** tap its bell for a pause (1 hour, 8 hours, until it is back) or weekly hours, like a NAS off every night. A "down" during quiet time is held, not lost.
- **Names from the DNS behind the router** (#120): devices on other networks get their reverse DNS name, also with Ports off. Never a packet to the device.
- **Devices that never answer ARP are seen** (#125): a device that keeps asking DHCP and announcing itself on Bonjour is listed among the new devices, with a note, and its card stays online while it is heard.
- **Laptops and phones in Wi-Fi power saving stay online** (#125): many sleep through the ARP sent to everyone, but answer one sent straight to them. Before calling a device offline, Vedetta now also asks it at its own MAC, and looks for an offline one the same way every 5 minutes. A device that is really off still goes offline.
- **Devices behind a repeater that lends them its MAC can be added** (#127): *Scan network* lists each of them by its address, not only the first one. Each gets its own card, without the name of the repeater, and goes offline on its own.
- **A phone with a rotating private MAC is followed** (D#123), no longer announced as a new device each time.
- **A Wi-Fi repeater or access point with old SSH is no longer a server** (#126): an SSH key type modern servers dropped years ago now says "old firmware", not "server".
- **The doctor sees a small switch going down:** 4 fixed devices dropping together, on a network of any size.
- **Log in English** (#121): the service log and its errors are in English, readable by anyone. The *Detailed* log of the page stays in your language.
- **The export for the developer:** different devices no longer share one placeholder; a MAC inside a DHCP client identifier is hidden too.
- **The type and family menus of a card fit the screen** (#133): when the row is low in the card, as on a phone, they open upwards. Before, the last families, *Appliances* among them, were past the bottom of the screen.
- **Vedetta starts itself again after a freeze:** when the host stalls for minutes and Vedetta stops answering, it is started again inside the app, also with the *Watchdog* of the app off. Before, it stayed stopped until started by hand.
- **An update with the page open saves everything:** the live view of the page kept Vedetta waiting at the stop, and the last minutes (DHCP names, cards) could be lost.
- **No more false `docker inspect` warning** at every start in the Home Assistant app.
- **Supply chain:** every Python package pinned by hash, signed provenance of the images attached to the release.

**For Docker users** (Home Assistant Container):
- **The two cards install themselves:** one line of `docker-compose.yml` gives Vedetta the configuration folder of Home Assistant. After one restart Vedetta is under *Discovered*, press *Add*: nothing to type.
- **Nmap and arp-scan inside the image,** from the compose file itself: `docker compose up -d --build`, and the first start needs no Internet.
- **The update window gives the new image line,** ready to copy: its two commands alone downloaded the same version again.
- **The compose file names the current release:** a new installation started from 1.2.1.
- **Sign in through a trusted reverse proxy** (D#81): with `VEDETTA_AUTH_HEADER` the user name your forward-auth proxy sends logs you in.
- **Images say what they are:** name, description and links to the guide in your update tools.
- **To update:** write `1.3.0` in the image line, then `docker compose pull && docker compose up -d`.

**Thank you** to temp for the proxy login, to Boebbele for asking for Docker and `latest`, to kim3ra-hub for the study of the repeater, to StefanHoferichter for the export of the old SSH repeater, to a-bali, Yinmeout, csaccani and palinkas-jo-reggelt for the clear reports, the exports and the patience in testing.

## 1.2.3 · Sestante
Scans again on new installations.

- **New Home Assistant installations can scan again** (#124): since Supervisor 2026.12 an app no longer gets the NET_RAW permission by default on a new installation (on every installation by Supervisor 2027.05). Vedetta needs it to find the devices, so it now asks for it. The Home Assistant security rating of the app goes down by one point for this.
- **A small hardening of the page** (code scanning): the order of the groups keeps only the names it knows.

**Thank you** to snattanzi for the clear report, with the cause already found.

## 1.2.2 · Sestante
Quieter, and in your hands.

- **"Don't touch" on every card** (#118, #119, #122): the shield next to the bell. Vedetta only watches that device and asks it nothing: no response time, no port, no deep search. Tap again to go back to automatic.
- **Battery devices sleep in peace** (#122): a fixed device known to run on battery (a doorbell, a sensor) is no longer timed every cycle; each question woke its radio. Phones and laptops still are.
- **"Add all" saves as it goes** (D#113): every device is saved as soon as its analysis ends, so a large network fills while the search runs, and a page closed half way keeps what was done.
- **Adding a network** (#114): the first button says "Try, then add", and Add comes into view after the try.
- **A lone printer port no longer silences a device** (#119): one unconfirmed 9100 makes it "calm", not untouchable; a real printer or an industrial port still is. A watched device behind the router is pinged again.
- **A deleted card is really gone** (#118): its MAC is no longer "known", so it can come back as new; "Forget" works also when ignoring.
- **"Multiple addresses" ends** (#110): a device seen at two addresses only in the past no longer keeps the warning.
- **Flow shows every device** (#95): also a type chosen by hand ("You") and a device without clues yet.
- **Up to 16 networks**, the main one included (was 8).
- **Docker: `ghcr.io/sived80/vedetta:latest`** (D#108) names the newest stable release.

**Thank you** to everyone who reported, measured and tested: a packet capture, an export and a few screenshots showed exactly where to look.

## 1.2.1 · Sestante
Every text in your language.

- **The Detailed log speaks your language** (#107): it lists the work of Vedetta (network roles, DHCP, searches, analyses) in the language of the page, no longer the raw lines of the service, which are in Italian.
- **The clues of a device in Flows speak your language** (#107), as in the device card; the card also translates five clues it left in Italian.
- **The time no longer wraps** in Flows, also with AM/PM.

**Thank you** to palinkas-jo-reggelt for the quick report and the screenshots.

## 1.2.0 · Sestante
Watch Vedetta work.

- **Flows (beta)**, a new card above the log: no black box, every question Vedetta asks and every answer, as it happens. Three tiles open one full-screen window, always live. On by default; it starts off on a computer under the minimum Home Assistant recommends (2 GB, 2 processors), and your choice is kept.
  - **Radar**: one sector per network or VLAN, the router in the middle, the exchanges going out and coming back.
  - **Flow**: where each device's type comes from, Vedetta, the announcements on the network or Home Assistant, with the points behind it. Tap a step to see its way in and out; zoom and move it like the radar.
  - **Live**: every ping, ARP round and announcement, newest first, with its time or "no answer". A service of the legend shows only its own.
- **No more scrolling the page behind a window:** with a card, Settings or any window open, the wheel moves only the window.
- **The export for the developer hides a long token in an address** (a guest portal's, a session's), as it hides a password.
- **The keyboard in the menus:** every pop-up menu takes the focus when it opens, the arrows move among its choices, Esc gives the focus back.
- **A note on every device** (#88): the room, cable or Wi-Fi, the ID on the label. The search finds it, the inventory export carries it, the export for the developer leaves it out.
- **Your own web address for a device** (#104): a reverse proxy, another port; the open button uses it. Only http or https.
- **"Probably an old MAC of <card>"** in the list of new devices (#97): a phone or a laptop with its old private MAC is not added twice; «Add all» leaves it out.
- **Filters** (#90, #93): «Flagged» and «To analyse» above the status badges, a brand of the legend filters the cards, the export window names the flagged devices.
- **A phone saving battery no longer goes offline and back every few minutes:** once it has come back three times from a short silence, Vedetta keeps it online through silences like those, up to ten minutes. A fixed device that keeps dropping is still told: that is a fault to see.
- **A device that is offline most of the time counts the times it was seen, not its outages** (#104): a sleep sensor that joins the network for a few minutes shows "4 appearances", no longer "5 outages".
- **"Scan complete: N new devices found" counts what the list shows** (#105): a device seen earlier and silent now is no longer counted.
- **Settings in the Permissions tile opens the app's Configuration page again** (#106), on Home Assistant 2026.2 and later.

**Thank you** to temp for the note and the filters, to Ekomak, duceduc and palinkas-jo-reggelt for the clear reports, the exports and the screenshots.

## 1.1.3 · Approdo
A card stays with its device.

- **A card follows the MAC of its device, not its address:** with short DHCP leases, the device that gets an address no longer takes the card of the one that had it, and a card follows its device to its new address while its MAC stays the same (#97).
- **Two devices with one name keep two cards:** a factory MAC on one card with another MAC on the other, or two kinds that differ (a tablet and a phone, a phone and a laptop you marked as a computer), are no longer merged as one phone (#97).
- **Restore gives an ignored card back as it was:** its name, your choices and its history, for a card ignored from this version on; before, it came back as a new device with nothing.
- **Two cards of one phone merged keep what you chose on either:** sharing with Home Assistant, the bell or a flag set on the newer card no longer goes with it.
- **"This is a new device" brings the card back at once**, no longer after ten minutes (#97).
- **A name you save stays yours**, also when it is the name the card already showed: a check no longer replaces it (#100).
- **A name taken from Home Assistant is kept while Home Assistant cannot say otherwise:** with its data off, or before it is read, the name no longer goes.
- **Vedetta says what happens before you lose something:** turning off *Home Assistant data*, removing a card from Home Assistant, turning off the events or *Restore defaults* when it would turn functions back on now asks first; ignoring a shared card says that Home Assistant loses it too.
- **Rename has a way back to the automatic name**, for a name chosen by hand.
- **The board in one list by IP address:** a button at the end of the search bar shows every card in one list by address; a second tap gives the groups back (#101).
- **Remove device, next to Ignore device:** the card leaves the board and comes back by itself, with its name, your choices and its history, when its device returns to the network after a while away; *Forget everything about this device* starts from scratch instead. A device whose card was lost is listed among the new devices again, without an alert (#103).
- **The kind of a card, and so its icon, chosen by hand:** a *Device* row in the edit mode, with a search field for the many kinds of *Smart home* (#102).
- **Fewer wrong types:** a port nmap names only by its protocol ("echo") is no word of the type after the deep search either; a device that declares a Zigbee coordinator is a hub, an air conditioner's Wi-Fi adapter that declares its local API is an air conditioner; KNXnet/IP is smart home (#95).
- An interface name such as `wlan0` is not taken as a device name.
- uvicorn 0.55.0, httpx 0.29.0; opentelemetry-api, which fastapi pulls in, held at 1.45.3 (1.46.0 made every request fail).

**Thank you** to Ekomak and ros-ste for the clear reports and the exports, and to pcmaster4u for the fix of the names, the list by address, the kinds by hand and the removal of a card.

## 1.1.2 · Approdo
Fixes from your reports.

- **An eye for "Under analysis"**, so it no longer looks like the deep search (#96).
- **The deep search counts only what it may touch:** printers and other devices Vedetta never touches are no longer "to analyse" (#86).
- **A VPN address the router answers for is not a second router** (#95).
- **A device on cable and Wi-Fi at once keeps one MAC** instead of changing it every half minute (#95).
- **Fewer wrong types:** a guessed port name ("echo") or an elided Italian article is not a word of the type (#95).
- **Private MACs are read in every writing**, also without separators (#92).
- **Home Assistant app:** the versions of nmap and arp-scan in the start log (#83).

**Thank you** to ros-ste and temp for the reports and the exports.

## 1.1.1 · Approdo
Vedetta speaks Russian, 3D printers get a place of their own, and many fixes that came from you.

- **Русский.** The whole page in Russian, thanks to pcmaster4u (#82).
- **A short menu.** The language stays first; theme, view, speed, the switches and the order of the groups are now in *General*. No more cut menu in the macOS app (#83).
- **MAC on the cards**, a switch in *General* (off by default).
- **3D printers** in their own subgroup inside *Printers*, recognised from the printer software on the network, never from a brand (#72).
- **Better recognition.** The device type and maker from nmap, also for slow devices (#71); a device behind a repeater that changes its MAC stays one device (#70); a robot vacuum with a camera stays a vacuum (#84); no more "SpotifyConnect" as a name (#85).
- **Safer.** Security rating 7 in Home Assistant (was 5): no extra privilege and an AppArmor profile. A password change closes every session, mDNS has limits, the export also hides the MAC in DHCP client IDs, and every build is checked for known vulnerabilities.
- **Docker:** the versions of nmap and arp-scan in the log, and a *Derived image* section in the guide (#79).
- FastAPI 0.165, PyYAML 6.0.4, Home Assistant base 2026.11.1.

**Thank you** to temp for the reports, the export and the review of the Docker setup, to Wyman42, Djoko-cli and pcmaster4u, and to everyone who asked for the MAC on the cards.

## 1.1.0 · Approdo
Vedetta lands outside the App store: **Home Assistant Container** users can run it with Docker. And groups that speak the language of Home Assistant.

- **Vedetta in Docker.** One `docker-compose.yml` for Home Assistant Container (Linux with Docker Engine): the same app, the same signed image, now also as `ghcr.io/sived80/vedetta`. A tile says whether Home Assistant is connected, and how to connect it. [Docker guide](https://github.com/Sived80/vedetta/blob/main/docs/DOCKER.md)
- **A login of its own, built to be safe.** No default password: you choose it with a one-time code from `docker logs`. scrypt hashes, sessions closed on the server, a growing wait after wrong passwords, protection from other sites and DNS rebinding, only two network capabilities, secrets in files. Reset from the host with `vedetta-passwd`.
- **Groups as Home Assistant sees them.** Ten groups at the top; inside *Smart home*, the families of the Home dashboard: lights and plugs, climate (blinds included), security, **gates and doors**, energy, appliances. Choose their order in the menu.
- **The type from Home Assistant.** The domains and device classes of the entities tell what a device is: a gate is a gate, a plug with a power meter stays a plug. Your own choice still wins.
- **The name tells the purpose.** *LED of the alarm* goes to security, *Zigbee gateway* or *BLE proxy* to the network, where gateways now live. A place alone (*Garage plug*) names no type.
- **Phones stay home** when Home Assistant's router sees any private MAC of their history.
- **New devices:** one cancel per row and a tick when done; *Add all* analyses three at a time. A notice in the first 48 hours, when names and types still settle.
- **Ignoring a device says where to restore it:** *Networks → Ignored devices* (#69).
- **GPL-3.0** from this version, with attribution terms in NOTICE (up to 1.0.3: MIT). *About Vedetta* in the menu.

**Thank you** to everyone on Reddit, Discord and GitHub who reported a problem or shared an export, and to loll31 and hruba202 for the French and Czech pages.

## 1.0.3 · Orizzonte
Automations in one click, and fixes from your reports.

- **Ready-made blueprints.** *New device on the network* and *Device went offline*, imported with one button from the README.
- **Richer events.** The Home Assistant events carry brand, type, kind and reason, and the notification of a new device says its brand and type.
- **A finer type for Home Assistant.** Each shared device has a `kind` attribute (switch, access point, NAS, TV, plug…) next to `type`, which stays the same.
- **Sleeping phones stay home.** A phone that stops answering while the router in Home Assistant still sees it at home stays online. *Sleeping phones* in the menu turns this off.
- **Home Assistant's own machine is always online**, and the accessories of a HomeKit bridge no longer give it their name.
- **New types:** ventilation, air quality and fitness (#62). Accents no longer matter when matching words.
- **A camera maker's prefix alone does not make a camera** (#61).
- **Public IP:** when the network redirects DNS, the Internet tile says so instead of staying empty.
- ***Add all* always ends** and lists every device it did not add, with the reason.
- **A large export is encrypted in a moment**, not minutes.
- Stricter code checks; the new ingress port name of the app base.

**Thank you** to claustro and everyone on Reddit who reported a problem or shared an export.

## 1.0.2 · Orizzonte
Fixes from your reports, and Vedetta now speaks French.

- **Français.** The whole page in French, thanks to loll31.
- **Phones keep their MAC.** A card shows the last MAC heard, even when the latest check heard none (#57).
- **Fewer false "offline".** Before saying a device is offline, Vedetta asks it once more by ARP.
- **Home Assistant on a /32 address.** The network is taken from the routes, or the /24 around the address, instead of Home Assistant alone.
- **No more "Gateway down" on a fresh install.** Until the gateway is added, its box shows "–".
- **The router's twins are routers**, and the router's own addresses survive a restart.
- **A faster, steadier export.** Masking is much quicker on big networks and shows "file N of M"; a running export is never lost; rotated logs follow the chosen period.
- Addresses that cannot be a device (all zeros, broadcast, group) are ignored. FastAPI 0.163.1.

**Thank you** to Ltek, loll31, vellanix and everyone on Reddit and Discord who reported a problem or shared an export.

## 1.0.1 · Orizzonte
Fixes and a clearer page for **Orizzonte**.

- **One tile per network.** The tiles at the top show each network Vedetta follows, all with the same layout. A wider side column keeps their texts whole.
- **One machine, one name.** A router or Home Assistant seen on several networks is now matched by its web certificate too, and, with SNMP, by the router's own addresses.
- **The network panel says what works today.** Behind the router, hidden devices and strays are marked as *coming*. A network with no device yet no longer asks for a firewall rule, and devices of a presence-only network leave the deep search count.
- **Nmap and arp-scan are installed when the app starts**, from the Alpine packages, instead of being shipped in the image. If the download fails, Vedetta tries again every 10 minutes.
- **Safer inside.** Bounded DHCP and Bonjour memory, saved atomically. `/healthz` answers only to Home Assistant. Stricter checks on requests, and a quieter log.

**Thank you** to everyone who tested the VLAN support and shared an export.

## 1.0.0 · Orizzonte
**Orizzonte** is Italian for *horizon*: Vedetta now sees past the router, remembers, and tells you when something goes quiet.

- **Networks behind the router.** Add a VLAN or another subnet, try it first, give it a name. Vedetta pings it every 15 minutes and finds the new devices there. Turn on *Ports* and it reads their ports and model too; with SNMP on the router, their MACs.
- **Alerts.** Ring the bell on a card: if the device goes away, a phone gets a notification, and another one when it is back. Recipients go in line, each after its own wait. *Send a test* checks it all. Nothing is written to Home Assistant until you turn it on.
- **Memory.** Each card shows its last 30 days, the quality of its link and the names it had. A new card sums up the last 12 hours. The device list can be downloaded as CSV or JSON, with MACs and IPs hidden if you like.
- **A card follows its device.** Presence comes from the device's own MAC, also when its address changes or a phone rotates its private MAC. One machine on two networks (your router, Home Assistant on a VLAN) gets the same name on both cards, side by side.
- **Every device gets in.** *Scan network* lists every device without a card, even one that was on at install and ignores broadcasts (#35).
- **Fixes.** Supervisor ingress errors on the live stream (#55), a stale name from Home Assistant no longer decides the brand (#36), encrypted export greyed out on a long history, large networks checked a slice at a time. The export for the developer now also hides every name a device has had and secrets in web addresses.

**Thank you** to everyone who shared an export, tested on VLANs and reported issues: this release is built on them.

## 0.13.2 · Bussola
A small fix for **Bussola**.
- **The page opens behind a reverse proxy.** Behind a proxy that adds its own security policy, or rewrites the scripts of a page, Vedetta showed `js.ha.error.title` instead of your devices. The page no longer needs inline scripts to start (issue #48).

**Thank you** to the person who reported it in issue #48.

## 0.13.1 · Bussola
**Bussola** is Italian for *compass*: Vedetta keeps its bearings when the network around it changes or reaches beyond it.
- **Scan network works on large networks.** With a mask of 255.0.0.0 or a /16 the search asked millions of addresses and ended in an error after two minutes. It now asks the part of the network around Home Assistant, the known devices and one more block, like the regular check; a /24 is asked whole as before.
- **No borrowed presence.** A card whose address is on another network (a device of a VLAN added by hand, a card left from an old network) is no longer asked by ARP. Some routers answer for those addresses with their own MAC: the card took the router's MAC and looked online even when the device was off.
- **A change of network is followed at once.** After new addresses or a new router, the network and the gateway on the Network card are right within a minute, without a restart, and Vedetta stops sending checks to the old addresses straight away.
- **Fewer packets.** The latency check of a device that does not answer ping uses an ARP request only on Home Assistant's own network; elsewhere nmap would have sent its default probes instead.

**Thank you** to everyone who shared an export, and to the people following multi-network support in Discussion #14: this release is the first part of it.

## 0.13.0 · Ascolto
**Ascolto** is Italian for *listening*: Vedetta listens better to the network and to what you reported.
- **Devices that stay quiet to a broadcast count as present.** Some devices (an LG TV, for example) do not answer the broadcast ARP of a scan but have just talked to Home Assistant: Vedetta now counts them on every network, without sending anything more (issue #35).
- **Ignored devices are left alone.** The check that looks for DNS servers on the network no longer asks the devices you ignored or marked as not to be touched (issue #21).
- **No more borrowed brands.** Some integrations (FRITZ!, for example) give the same placeholder model to every client they see. That model and its maker are no longer shown as the product and brand of your devices (issue #36).
- **Services announced later are seen.** Vedetta asks again for the mDNS service types, at intervals that grow from one minute to one hour, so a device that starts announcing after the app is up is no longer missed. Malformed service types sent by a device are left out instead of filling the log with errors.
- **Clearer first steps.** With an empty list, the page now says what to do: *Scan the network*, then *Add all* or the + of each device (Discussions #19, #37).
- **Tidier and safer inside.** Private MAC addresses with no card, gone for 30 days, are forgotten at night; the pause and the registry cache are saved whole; a stricter security check of the code runs at every change.

**Thank you** to the people who opened issues #21, #35 and #36 and Discussions #19 and #37, and to everyone who shared an export.

## 0.12.0 · Sigillo
**Sigillo** is Italian for *seal*: the app now comes sealed from GitHub, and what you share with Home Assistant is easy to see and to tidy up.
- **Signed images.** Home Assistant no longer builds the app on your machine from whatever the repository holds: it downloads an image that GitHub built from the release tag, with a signed record of where it came from. Anyone can check it: `gh attestation verify oci://ghcr.io/sived80/amd64-vedetta:0.12.0 -R Sived80/vedetta`. Installing and updating are quicker too.
- **A Cameras group.** Cameras and video recorders (ONVIF, RTSP, Reolink and the cameras Home Assistant knows) have their own group and icon instead of sitting with the media players, and Vedetta handles them gently, like other fragile devices.
- **No fixed port.** The app no longer takes port 8766 on the host, so it cannot clash with another app: Home Assistant picks a free one. If the app hangs, it stops itself, so the watchdog of Home Assistant can start it again.
- **See what you share.** A device shared with Home Assistant carries the Home Assistant mark on its icon, and *Exposed MQTT N* on the MQTT tile is a filter: one tap shows only the shared devices.
- **Tidy up the devices learned from Home Assistant.** *Networks seen by Home Assistant* lists the adopted devices with *Remove*, also when the function is off, and turning it off offers to remove them all. Trackers away for more than 30 days are no longer offered.
- **Fewer false double NAT warnings.** Before saying *double NAT*, Vedetta asks the router (UPnP) for its public address; when it cannot tell, it says *maybe*.
- **Fewer wrong names.** *Spotify Connect* and generic names with the number mDNS adds on a clash (*none-2*, *Spotify Connect (2)*) are no longer used as device names.
- **Safer page.** Stricter browser rules on what the page may load and run, no API documentation pages, and text read from the network is cleaned of control characters before it is kept or shown.

**Thank you** to everyone who shared an export, to the people who asked for the cameras (issue #21), the free port (Discussion #20), the clean-up of learned devices (Discussion #16) and a way to see what is shared (Discussion #17), and to everyone who reviewed the code on Reddit.

## 0.11.0 · Polso
**Polso** is Italian for *pulse*: Vedetta now takes the pulse of your network, for everyone.
- **The network doctor.** A new tile of the Network card, *Network health*, opens a screen with four checks: two devices on the same address, a device that restarts again and again, many devices that drop together (a switch, an access point, the power), and a gateway that suddenly answers slower. Each finding says who, what, since when and what to do. Phones are left out of the checks on drops: their Wi-Fi sleeps on purpose. It only reads what Vedetta already measures and sends nothing to your devices.
- **Networks wider than a /24.** On a /22 or wider, the gateway tile shows the real subnet and counts every device in it, and the devices Home Assistant sees on that network are one network, not one per /24.
- **A quieter log.** With *Networks seen by Home Assistant* on, the reading is written in the log when something changes, not every minute.
- **Pick the hour of the nightly maintenance.** A new option, *Night maintenance · Hour*, moves it away from 03:00, for example when backups run at the same time.
- **Only Home Assistant can open the app.** Requests from the host itself are refused too: with the host network, another app could otherwise reach Vedetta without signing in.

**Thank you** to everyone who shared an export, to the people who reported the /24 in Discussion #15, to the people on Reddit who reviewed the code, and to whoever asked for the night hour in Discussion #18.

## 0.10.0 · Ponte
**Ponte** is Italian for *bridge*: Home Assistant and Vedetta, and the networks Vedetta cannot reach on its own.
- **Devices on other networks.** If the integration of your router in Home Assistant tracks the devices of a network Vedetta does not scan (a VLAN for smart-home devices, a guest network), Vedetta can now show them: menu → *Networks seen by Home Assistant*. It is off until you turn it on, it reads only what Home Assistant already knows (address, MAC, name, connected or away) and it never probes these devices. The ones you adopt get a card like the others, in the group of their type, and their name, type and brand can be changed.
- **Fewer wrong names on cards.** A card no longer keeps an automatic name that was announced by another device: when the device behind the card sends a different DHCP fingerprint from the one that announced the name (a device that takes an address another one had), the name stops applying. Names you chose, or that come from Home Assistant, are never touched.
- **The right message after *Share with HA*.** It used to say *Removed* when a device was added and the reverse, and a failed save showed the error and the success message together.
- **A quicker plain export.** The *Export (plain)* button no longer waits for the size estimate, and the estimate is asked again, up to three times, when it fails.

**Thank you** to everyone who shared an export: real networks made this release possible.

## 0.9.0 · Sintonia
**Sintonia** is Italian for *tuning*, being in tune: one more language, cards that stay true to their devices, a steadier page and a quiet check of how your network is doing.
- **German.** Vedetta now speaks German too: the whole page, the Configuration tab and the documentation line. It is a first translation and has not been read by a native speaker yet: corrections are welcome.
- **A card no longer stays online because of someone else's address.** When two devices swap addresses (a PC that takes the address a phone had), the answer to a probe no longer keeps the wrong card online, and the two cards swap their addresses. Fixed after a real case.
- **A steadier Network card.** It is built once, so an open screen or a click in progress is not lost when the page refreshes by itself; in the stacked layout (narrow window, phone) the log sits right under the card; the side column keeps its height and scrolls; the open log list is at most 340 px or 45% of the height.
- **No scroll bars drawn.** Everything still scrolls with the wheel, touch and keys.
- **Gentler on slow devices.** The full port scan of a slow or fragile device goes in small steps, resumes where it stopped and waits after a failure, and heavy background scans pause while the system is busy. The report gains a few load figures (percentages only).
- **Fewer false port alerts.** A device that does not answer a scan, or only changes its temporary ports, is no longer reported as having closed ports: a change has to be seen twice in a row.
- **A clearer log.** It now says why two cards of one phone were not merged, and an empty deep search is only information for a device with no real port.
- **A first network health check, running quietly.** It looks for repeated restarts, many devices dropping together, a step in the latency of the gateway and an address used twice, and keeps what it finds in a small table of the local database for 90 days. Nothing leaves your network, and it is shown only in the debug mode (three taps on the logo) while it collects data: a later release will switch it on for everyone.

**Thank you** to everyone who shared an export: real networks made this release possible.

## 0.8.0 · Vetrina
**Vetrina** is Italian for *shop window*: the page you open every day, redrawn so that what matters is the first thing you see.
- **A new Network card** in the Home Assistant style: the state of the network at a glance, a tile that rotates between latency, gateway, Internet connection and what Vedetta knows, a full-width search and one scan button. Light and dark.
- **Devices found, where you look.** The list opens inside the Network card, with plain icon buttons and the full MAC address.
- **A tidier device card.** Each fact appears once, *Customize card* and *Ignore* sit in a three-dots menu, and the pop-ups behind the (i) are compact.
- **Foldable groups.** Each group closes from its heading, and Vedetta remembers what you closed.
- **An update tells you.** A red dot on the menu button shows when a new version is available.
- **You decide what leaves your network.** Three switches in the Configuration tab, all on by default: the public IP check, the path to the Internet and the update of the manufacturer list. A function that is off sends nothing.
- **A simpler Configuration tab.** Short names and descriptions in English, Italian and Czech, the log level first, and no language option: the page follows Home Assistant, and each person picks theirs in the menu. If you had set options that are gone, Home Assistant may write a one-line warning in the log: nothing else changes.
- **An accurate MQTT tile.** It counts only what you share and follows the broker as it changes.
- **Smaller things:** the menu shows how many devices are ignored, the buttons share one size, the pause window is narrower.
- **Fixed:** the scan button stretching at a click, a grey box when tapping on a phone, the space under the card, the three taps on the logo for the debug mode, and the badge of the advanced search.

**Thank you** to everyone who shared an export: real networks made this release possible.

## 0.7.1 · Calibro
**Calibro** is Italian for *caliper*: precision in dimensions, alignment and diagnostic inspection.
- **Found devices card alignment & dimensions**: Perfectly aligned top action buttons (*Add all*, *Cancel*) with row action buttons (*Add*, *Ignore*) with zero-pixel offset across desktop and mobile screens; widened buttons to prevent text wrapping across all languages.
- **Enriched Diagnostic Bundle**: New state/analysis.json providing clear, privacy-safe diagnostic inspection of device analysis states and confidence scores without leaking personal or device names; atomic MQTT connection status in manifest.json.
- **Privacy & Security hardening**: User notes sanitized against invisible Unicode characters (zero-width spaces, bidi overrides) and proper names; injection resistance for problem reporting.
- **Home Assistant MQTT IP Diagnostic Sensor**: Dedicated IP address diagnostic sensor added to shared devices in Home Assistant via extensible MQTT component discovery.
- **UI refinements**: Device report flag icon styled in primary theme blue; animated analysis indicator dots.

## 0.7.0 · Lente
**Lente** is Italian for *lens*: Vedetta now looks closer — and it is built so that you can trust what it tells you.
- **It says when it doesn't know.** A device it cannot name with confidence gets a lens on its icon (a clock while it settles, a question mark after a week) instead of a confident wrong guess. The analysis is read-only: it changes nothing and sends nothing to your devices.
- **Every guess comes with its proof.** Open any card and see the clues that decided it. This release fixes the clues that misled: a router brand called Tenda is no longer a curtain, an inverter is no longer a PC, WiiM players are audio, UniFi and MikroTik clients stop being "routers".
- **Checked on real networks, not on hunches.** Each fix to the recognition started as a test that failed, and had to pass against more than 400 devices from real home networks shared by users, and thousands of generated cases, before it was allowed in.
- **Safe by design.** Vedetta checks what a device announces before asking it anything, stays away from printing and industrial ports, and the export hides more of your home. Still no cloud, no account, no telemetry.
- **A way to leave a device alone.** The engine can now keep away from a fragile device (normal, calm, or none): the switch on the page comes in a later release.
- **Home Assistant.** The share button waits for MQTT; repeaters and big networks are steadier.
- **Newly added devices.** They keep the ports the search saw (a slow device, such as a cheap video recorder, no longer starts with none), the Alexa label *expiscor* is never taken for a name, and the invitation to star the project waits two days of use.
- **A fairer port search.** The test that decides whether a device is slow now runs alone, so searching many devices together no longer makes normal ones look slow and lose their ports.
- **Rebuilt inside.** Small modules, brand tables as plain data files, a pinned base image: easier to read, fix and extend.

**Thank you** to everyone who shared an export: real networks made this release possible.

## 0.6.3 · Sordina
**Sordina** is Italian for *mute*: a quiet fix. Vedetta no longer sends anything to the printing ports of a printer.
- **Printers**: the web check and the certificate check asked every open port of a device, including the raw printing ports (9100-9107 and 515). A printer prints whatever arrives there, so a few sheets with the text of the request could come out. Those ports are now left alone; everything else is checked as before. Thank you to the person who reported it.

## 0.6.2 · Respiro
**Respiro** is Italian for *breath*: a small update that lets your network breathe. Vedetta no longer asks every address of the network at every check, which a weak Wi-Fi, a repeater or a mesh could feel as a burst. Thank you to everyone who reported it, with such careful tests.
- **Lighter checks on a normal network** (up to a /24): the whole network is asked once every 5 minutes, to find new devices; the checks in between ask only the devices that are configured (for 46 devices, 46 requests instead of about 625). Every request is spaced 20 ms from the next instead of a burst of about 500 packets a second.
- What changes for you: a *new* device can take up to 5 minutes to appear, and a device that changed address is followed within 5 minutes; *Scan network* and the refresh by hand still ask the whole network at once. Presence of the known devices works as before.

## 0.6.1 · Velo
**Velo** is Italian for *veil*: a small update that makes the export for the developer hide more of your home. Domain names (a family name, a dynamic-DNS address) and IPv6 addresses are now covered, as are the addresses and names that already were. Thank you to everyone who sends an export: it is the reason we look at it so closely. 🎉
- **Export for the developer**: domain names (a family name, a dynamic-DNS address, `nas.home.example.com`) and IPv6 addresses are now hidden too, and the safety check before the file is made looks for them; public infrastructure (`github.com`, `pool.ntp.org`, ...) and file names stay readable. Found with a new test that fills a house with random addresses, names and domains.

## 0.6.0 · Babele
**Babele** is Italian for *Babel*: Vedetta now speaks more languages and learns to understand yours. The first translation made by the community is here, **Čeština**, and any language can be added with a folder of texts. Thank you, hruba202, and thank you to everyone who sent a report: the care for large networks in this version comes from them. 🎉
- **Czech** (Čeština): the whole interface and the server texts are translated, a contribution of **hruba202**. Děkujeme!
- **Language**: the app now follows the language of Home Assistant (or the browser's) and each person can pick their own in the menu (⋮). The choice is kept on the server for their Home Assistant user, so it follows them to every browser and device; "Automatic" gives it back. One field with a globe replaces the language buttons, ready for more languages (a new language is a folder of texts: see *Add a language* in the development notes). The option `language` is now `auto` by default (an installation that has `en` or `it` set keeps it as the default for everyone).
- **Large networks**: the periodic check asks the whole network only up to a /24 (254 addresses), as always. On a wider network (a /16 has 65,534) it asks, in every cycle, the network around the machine, the known devices and one more block of 256 addresses, in turn; what each block told is kept, so the list fills in and goes on after a restart. A block seen for the first time is a starting point, not a flood of "new devices".
- **Guards of the check**: two automatic checks are never closer than 10 seconds (a refresh asked by hand is immediate); an `arp-scan` that does not end is closed after a minute; the log tells, once an hour, how the checks went, and warns if checks come in a chain (with the cause) or one is slow.
- **Export for analysis**: the manifest now says how the service is doing (sizes, times and counts: how big the network is, how long the checks take, memory), never an address or a name.
- **The star** on the menu opens the project page at its README.

## 0.5.0 · Telaio
**Telaio** is Italian for *frame*: the frame of Vedetta has been rebuilt, and on it come new windows and a lot of care. Thank you to everyone who sent a report: several fixes in this version come straight from your exports. 🎉
- **The version is shown** at the bottom of the menu (⋮), small and grey: "Vedetta 0.5.0".
- **Scan network**: when the card of the devices found appears the page no longer scrolls down to it; the card opens under the network card and what is below (the log) slides down.
- **Brand logos**: a logo that is white (Sony) was invisible on the light theme; a logo whose colour would vanish on a theme is drawn in the text colour of that theme.
- **The (i) pop-ups** of the device sheet (what decided a name, a brand, a group): a long one is no longer cut at the end of the screen. It opens below the button or above it, wherever there is more room, is never taller than the room and scrolls inside; the same on a phone and on a computer. Scrolling it no longer closes it.
- **Status line** under the circle ("Updated now · next check in 24 s"): on a narrow screen it no longer breaks in the middle of a phrase; the two parts go one under the other ("Updated now" / "next check in 24 s"), on purpose. The wording is unchanged.
- **Menu, speed** (Fast / Normal / Relaxed): the time is written inside each button (10 s, 30 s, 1 min); choosing one lights it at once and the menu stays open, so the line under it (when a device is called offline) can be read. Before, the menu closed and, until the next check, no button looked chosen.
- **Menu**: the *Export for analysis* entry has the same colour and size as the entries above it (it was faded); its icon looks as big as theirs (the download arrow fills less of its box).
- **Search methods** window redone: the three searches are tabs (Initial / Associative / Deep); under them the functions of the chosen search sit in three panels by risk (closed at the start), with counters (on / intrusive / risky) that follow the switches. The window keeps its size while switching, only the list scrolls. Texts are shorter.
- **A star, once**: after a few days of use a small star appears on the menu button, and the first time the menu is opened its first entry, *Light a star*, links to the project on GitHub. It is shown only once in the life of an installation (the server remembers it, so another browser or an update does not bring it back; an installation that already has history sees it once after this update); clicking it makes the entry disappear at once. The option `star_hint: false` switches it off. Nothing is sent anywhere.
- **Ignored devices** window redone: fixed size with the list scrolling inside, rows of two lines with only the three dots on the right (*Restore*, *Forget*), a round + button to ignore by hand with guided typing (the colons of a MAC appear by themselves; in an IP address the right arrow writes the dot), *Restore all* and *Forget all* below. *Restore* and *Forget* (new: the device leaves the list and the app forgets what it remembers about it: the known MAC, its DHCP name and Bonjour card) both give a 5-second countdown: the pressed item becomes *Undo* with a colour sliding across it; leaving the menu lets it run on, from the dots of the same row it can still be undone; at the end a notice says what was done. Each row has its own countdown; the group buttons are locked while any countdown runs.
- **Two different devices at one address**: when the router gives the same address to two devices switched on in turn (a laptop and a game console), the card keeps the name, brand and type chosen by hand, as always, but Vedetta now notes it: a line in the device sheet (*Behind this address* and *Why they look different*) and one entry in the log, once. It judges only with strong evidence (at least two independent families: DHCP family, recognised type, DHCP name, Bonjour name, Home Assistant model) and stays silent for phones with a private MAC, a MAC behind several cards (a repeater that clones it), a network role, or the same device with two network cards.
- **Search methods**, saving: many quick changes of the switches could reach the server out of order and leave an older choice saved. Now every write (a change or *Reset to defaults*) goes through one queue, one at a time and in the order of the clicks, and the last choice is always the one kept.

## 0.4.7
- **Card of the devices found, narrow screens**: under about 480 px the *Ignore* and *In progress* buttons were empty (the text went away and the icon that should replace it stayed hidden too). Now the icon is shown.

## 0.4.6
- **Nothing changes on the screen.** The page of the app is now kept in parts (one file per feature: export, deep search, network card, tiles, devices found, log, device sheet), joined by the app into the same script and style as before; its style lost its overlapping corrections (95,362 → 85,335 characters). Proved by comparing the computed style of every element of the page in 18 states, light and dark, wide and narrow: no difference.
- **Time zones no longer depend on the system**: the time zone list (`tzdata`) is now part of the app's dependencies.
- **Docs**: the link "the weights, in the open" opens its section, not the same page.
- **Project**: the tests run on GitHub at every change; `SECURITY.md` says how to report a security problem privately; tools to compare styles, fingerprint the served files and replay real exports through the recognition rules.

## 0.4.5
- **Devices tracked by a router integration are no longer read as routers.** An integration like MikroTik, UniFi or FRITZ!Box lists every client it sees as a Home Assistant device (with only a `device_tracker`), and the name of the integration was counted as a word of the *router* kind: eleven Shelly Pro relays tied between *router* and *IoT* and ended in *Other devices*. Now the integration is counted as a clue only when the device has other entities than the tracker (the router itself has sensors, switches, buttons...; this holds for every integration, not only routers), and the text that comes from Home Assistant (`ha_*`) no longer counts as words said by the device. *(Read from a real export sent by a user.)*
- **A device that Home Assistant knows, but whose integration is not in the table, is no longer left in *Other devices*.** What it does in Home Assistant says something: a climate, a switch, a light or a sensor means a smart device; a media player or a camera means media. (An air conditioner, an IR emitter and a smart switch, known only through their own integration, were *Other devices*.)
- **The model a device declares about itself beats the banner of a port.** A word in the model (mDNS, UPnP, its own interface, Home Assistant) counts as a declaration, and *camera* counts as a camera there (it is not a word on its own, because *camera* is also a room). Two cameras were read as routers because of a wrong banner ("zigbee controller") on a HomeKit port, and a HomePod as media: they are now media and audio. *(Read from two real exports sent by users.)*
- **External links on the cards** *(reported on GitHub, #3)*: a page that answers *403 Forbidden* is a refusal, not a login, so it no longer counts as an "open web interface" (the UPnP port 1400 of the Sonos speakers answered 403, and the card offered a link that only showed the error). A login that asks for credentials (401) still counts. And when the port a device was added with is closed but the scan shows another open web service on it (Glances on port 61208 of a computer, the link pointed to port 80), the link now points to that port.
- **Search box and circle** of the network card are as far apart as the circle and the buttons under it.
- **Deep-search badge**: it is always shown (it was lost when the network card was rebuilt, and came back only when the menu was opened) and it goes down when the search ends (the count was taken from a list that was not updated).
- **Card of the devices found**: *Cancel* on the list of a search closes that list, and the devices the app saw on the network by itself stay as a second card; *Cancel* on that one closes the card until a device not seen before appears (a search you ask for shows them again); a device brought by the card itself is saved and the card goes away by itself after the tick.
- **Flag a device**: the text box is tall from the start and the text starts under its label (it used to slide under it). The buttons *Flag* and *Remove the flag* no longer stick: the server answers at once and reads the device again behind the answer (it waited for a probe over the network), and the page no longer rebuilds every tile after the choice.

## 0.4.4
- **New export window**: it asks first **who the export is for** (*For the developer*: masked and encrypted, up to 20 MB; *For me*: your data as it is, not masked, no limit) and then **which days** (two taps on the columns, the buttons 2 / 7 / 20 days and All, the chart can go back up to 90 days), with an estimate of the size. A progress list shows each step (collecting, masking, safety check, fixing, encrypting). What the check finds is replaced by itself; what cannot be replaced is listed (up to 10 values, only on screen) and you choose *Remove* or *Keep* for each. The log, the journal and the history are cut to the days chosen.
- The export file has a `format` number in `manifest.json` (2 for this one) and the destination and period; `tools/riepilogo_report.py` prints it and warns about older or unmasked exports.
- **Deep search**: choosing *All devices* or *Never analysed* in the menu now starts the search at once (no confirmation pop-up). While a deep search started from the top buttons is running, those buttons (the arrow and its badge) are switched off until it ends; the search of a single device can always be started (only the device already being searched is switched off), and *Scan network* is independent.
- **Flag a device for the report**: in the device sheet, *Flag this device* adds a short note (what is wrong). The export for analysis then has a section `state/focus.json` with that device's card, evidence, last 14 days of history (presence, MAC changes, the MACs seen) and the note. Up to 5 devices. Everything is anonymised like the rest, and a single word of a device name written in the note is masked too.
- **Export**: two different devices that announce the same name (for example the service name an app announces from every phone) no longer get the same placeholder in the anonymised export. Each device keeps its own, so two phones are no longer read as one.
- **New card for the devices found**: the ring in the icon of each row turns while the device is analysed and closes into a tick when it is saved. *Add all* and *Cancel* sit in a bar under the title, in the same columns as the buttons of the rows, so nothing moves when you press a button. *Add* on a row turns into *Cancel* for that row; after *Add all* the only *Cancel* is the one in the bar; at the end it becomes *Close*, which closes the card. On a narrow screen the main button stays beside the device and the others become small icons.
- **Device sheet**: the *Share with HA* button is always shown (without the MQTT link it is saved and applies when the link is active); the buttons under the sheet shrink on narrow screens; *Flag this device* and *Remove the flag* answer at once; a flagged device shows a small flag on its tile; the arrow of *More attributes* is the same as the one of the *Type* row.
- **Export window**: the chart of the days has full columns (easier to tap) with a light wave.

## 0.4.3
- **A device gets its best name**: a name that says what the device is (a known brand and a model number, like `Xiaomi-14` from DHCP) now outranks an opaque label from a more reliable source (like `expiscor`, the instance name of an Alexa service). The saved automatic name is re-evaluated at every check, so devices you already have are corrected without a new deep search. A name you chose never changes.
- Data per MAC, for analysis only: the history database also keeps what each MAC looked like and what a card carried over when another MAC started answering at the same address. It shows nothing and decides nothing; it goes into the anonymised export.

## 0.4.2
- **Sky boxes are Media** (they were a tie between Audio and Media, or Audio): AirPlay and Spotify Connect are supported by TVs, boxes, soundbars and speakers alike, so the *words* "airplay" and "spotify" no longer say "audio" (the services still count a little), and a new signature recognises the Sky Q boxes (brand Sky, model ESi… / EM…). *(Read from a real export sent by a user.)*
- **Amazon Echo devices are no longer "Network equipment"**: they announce the Matter service, and "matter" and "thread" were words of the hub kind. They are protocols, not roles, so they were removed from it. A Philips Hue hub that only announced Matter goes to Smart home as well. *(Same export.)*
- Corrections like these apply to the devices you already have as soon as the app restarts: the group is worked out again every time from what was saved, nothing has to be scanned again (see "After an update" in the docs).

## 0.4.1
- A **Chromebook is no longer an Apple phone**: ChromeOS asks for the same DHCP options as iOS, so it was read as an iPhone (brand Apple, group Phones and tablets). Its DHCP vendor class (`chromeOS`) now tells it apart: it is a computer and gets no brand from the fingerprint. *(Reported on GitHub, #1.)*
- A **Fairphone is a phone**: Fairphone (and Murena, the e/OS maker) only sell phones, so the brand alone says "phone"; the Android DHCP class by itself was not enough with a factory MAC address. *(#2.)*
- **The export no longer refuses to run.** Cause: the safety check took the multicast groups the app writes in its own log (`239.255.255.250` for SSDP, `224.0.0.251` for mDNS) for "public addresses", while the masking rightly leaves them alone, so the whole export was refused ("masking could not be guaranteed"). The check and the masking now use the same rules, and a test feeds them thousands of address shapes to keep them in agreement. Besides, if one file ever cannot be masked, only that file is left out: `manifest.json` says which one and the kind of problem (never the value) and the page warns that some files were left out. Any `192.168.*` or `172.16-31.*` written with dashes is masked too. *(Reported by two people, one of them on GitHub, #1.)*
- **Documentation**: the README, the docs and the issue form now say it plainly: give Vedetta 24 hours (48 is better) before judging a device or reporting it. The issue form asks to confirm it.
- **Two leaks closed in the masking itself**, found by the new tests that feed it every message the app can write: an address right after a word that ends in "ver" (`Server: …`, `DHCP DISCOVER: …`) was taken for a version number and left readable, and a MAC written right after a word and a colon (`mac:AA:BB:…`) was not recognised. A line the masking still cannot clean is now replaced by a note (`[line removed: …]`) and the rest of the file is kept; the manifest counts the lines. If the export fails for any other reason the page now says so and the reason is written in the log.

## 0.4.0
- **Certainty bars** in the device sheet: the rows Name, Brand and Type have a thin bar with the certainty (how it is worked out is in the README) and an (i) that opens a small pop-up with what decided it and the hypotheses it rejected, with the reason. Pressing outside the pop-up closes it.
- **Deep-search badge**: an orange badge on the corner of the arrow next to "Scan the network" says how many devices were never analysed in depth (all of them on the first start, nothing is shown at zero). Opening the menu, the same badge flies into the "To analyse" tile and comes back when it closes. The menu now has two tiles (All | To analyse) and one note, instead of two repeated lines, and says that the search also starts by itself at 03:00.
- **Time zone from Home Assistant**: the nightly maintenance (03:00) and the time in the log follow the time zone of Home Assistant (it was fixed to Rome). Without Home Assistant, the container's time is used.
- **Export for analysis** now also contains the evidence of every device (`state/evidence.json`), the numbers behind "phone" (score, reason and how many private MACs were used, never the addresses), the offset of the time zone, how many devices never had a deep search and counts about the merge of phone cards. Everything goes through the same masking.
- **Phones with private MAC addresses**: a card that has used two or more different private MACs counts as a phone or tablet. A replaced network card or a MAC lent by a repeater does not.
- **Duplicate phone cards are merged**: when a phone changes address and leaves an offline card, two mobile cards with the same distinctive name, at least one online and never online together for more than 30 minutes, become one (the older card, with its history and your choices). Nothing is merged if it is not clear. A notice in the log says it happened.

## 0.3.9
- Export for analysis: public addresses are masked too, **also the ones the app never announced**: your own public IP written in an old line of the log, the routers of your provider on the way out to the Internet, any address that is not a well-known public DNS. Before, only the address read at the moment of the export was known, and right after the app restarted it was not known yet. The final safety check now refuses the export if any such address is left.

## 0.3.8
- Export for analysis: the device ids (`scan-192-168-1-5`) carried the real network written with dashes and were not masked; they are now masked like any other address (`scan-10-0-0-5`), in every file and in the history database.
- Export for analysis: also masks every name in the registries of the house (Home Assistant, Bonjour, DHCP), even for devices that are not on the board, email addresses, and passwords, tokens and keys written in logs or text. A final safety check refuses to export anything if something readable is left, instead of delivering a half masked file.

## 0.3.7
- Export for analysis is anonymised: IPs keep the last number (`10.0.0.x`), MAC addresses keep the manufacturer prefix, names of devices, areas, DHCP and Bonjour hostnames become `iPhone-1`, `Thermostat-1`, `Area-2`... The same value always gets the same placeholder in every file (JSON, log, history database), brand, type, ports, times and scores are left as they are, and the real devices are not touched. The table placeholder → real value stays on your machine and is never in the zip.
- Two ways to export: the button makes an **encrypted** `.txt` (sealed with the author's public key, safe to attach to a public GitHub issue), the arrow next to it a **plain** `.zip` for you or someone you trust. The dialog explains what each one is for. If encryption is unavailable nothing is exported: it never falls back to a plain file.
## 0.3.6
- Brand logos reach more devices: "AdGuard Team" (the name Home Assistant gives) is recognized as AdGuard, a host named "MSI" is an MSI, and a host named "Node-RED" (or serving its page) is Node-RED, even when the network card or the virtual machine says something else.

## 0.3.5
- Brand logos: a big faint logo on the right of each card, cut by the edge, and in the device sheet; in list view the logo replaces the icon in the circle, tinted with the brand colour. 58 brands to start with (Simple Icons and Dashboard Icons, shipped with the app, no Internet request). A brand without a free logo shows none; chip makers never get one. The logo follows the brand shown now, so a brand changed by hand or by a new clue changes it.
- New brand "Magic Home" (the maker is Zengge): recognized from the name, the MAC prefix or the manufacturer declared by Home Assistant.
- The software running on a device now wins over the maker of its hardware: Tasmota and ESPHome are recognized from the web page, so a Sonoff flashed with Tasmota is a Tasmota device.

## 0.3.4
- Pause: the bar under the first card now follows the pause. A timed pause turns it orange and it fills while the pause runs, full when the service resumes; stopped until resumed it is solid red.
- "Open web interface" only appears when an open port really serves a page for people (a normal page, a redirect or a login). Ports that answer 404, 400 or a few bytes of API output (a TV's control service, a streaming stick) no longer get the button, and the button opens the port that does serve the page, with https where needed. Devices analysed before this version keep the old rule until their next deep search.
- Response time: when a device does not answer ping (a PC with the Windows firewall, a sleepy IoT device) the app now measures the ARP round trip, which every device on the same network must answer. If nothing answers, the value stays empty.
- The page check now reads the whole answer instead of the first packet, so small servers that send headers and page separately are no longer taken for empty.

## 0.3.3
- Deep search "not yet analysed": a device that answers nothing useful (a phone with every port closed) is no longer listed again and again. The search now remembers it was tried ("Deep search: nothing found" on the device card), and the nightly run waits as long as for any other device.
- A deep search no longer erases what a device announced earlier (Bonjour name and model, UPnP, NetBIOS). A phone that was asleep during the scan keeps its identity instead of falling into "Other devices". If the scan finds no open port at all, every previous clue is kept.

## 0.3.2
- Log card: the "Log level" button now sits on the same column as the title arrow, and the "Search the log" field is slightly more compact.
- Start-up messages of the app (`run.sh`) are now in English, like the documentation and the code comments.
- Documentation: install steps checked on a real Home Assistant, correct direct links (`/app/<name>`), and a note on what improves over time.

## 0.3.1
- Deep search: the menu next to "Scan network" has a second item, "Deep search: not yet analysed…", that analyses in depth only the devices that never were (the ones with no "Last deep scan" date). When every device has already been analysed, the item is disabled.

## 0.3.0
- More solid recognition: clues add up by family (the same fact, like Cast, counts once), ports have a cap, and two categories tied on weak clues stay in "Other devices".
- Product signature catalog (`app/data/signatures.json`): the declared model decides where generic signals are ambiguous (Google Home vs Chromecast, Fire TV, PlayStation, Proxmox...).
- Debug mode: list of the clues with their family and points; app documentation updated.

## 0.2.1
- Memory of Bonjour (mDNS) names per MAC and continuous listening for announcements: sleeping phones (iPhones with a private address) keep the name once it has been seen.
- Page titles that are a software name with a version no longer become the device name; the declared DHCP class (e.g. PS3) counts as a clue for type and brand; consoles added to the types.

## 0.2.0
- Home Assistant data (device registry, read-only) as a source of name, brand, model, area and category; new "Home Assistant data" step in the search methods. Needs the `homeassistant_api` permission.
- Sharing with HA by choice: each device card has "Share with HA" / "Remove from HA". Home Assistant shows a "Vedetta" device with the shared devices as sub-devices, without merging into existing ones.
- Categories reduced to 9; names from the network role (DNS server, Repeater...), placeholders recognized, brand and type editable by hand.
- Device card: fixed attributes and a "More attributes" drop-down; debug mode (3 taps on the title) and export for analysis.
- Classic page removed: only the `/ha` dashboard through ingress remains.

## 0.1.0
- First version as a Home Assistant app: ingress, data in /data, MQTT discovery.
