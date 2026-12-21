# Architecture — a map for someone opening the code for the first time

[← Back to the README](../README.md) · [Development](DEVELOPMENT.md) · [How it works](HOW_IT_WORKS.md)

This page is written to be read in ten minutes. The index at the end is generated from the code (the first sentence of each module's docstring), so it is always current.

## Start here

1. Read [`vedetta/app/main.py`](../vedetta/app/main.py): it starts everything (`lifespan`) and mounts the routes. Nothing imports it except the tests.
2. Read [`vedetta/app/state.py`](../vedetta/app/state.py): `DeviceState` keeps the card of every device and drives the periodic check; the work itself is in `state_cycle.py` and `state_support.py`.
3. Read [`vedetta/app/scan/probe.py`](../vedetta/app/scan/probe.py): `probe_device` builds the card of ONE device. Names, web addresses and the pipeline of a deep search are in `probe_names.py`, `probe_web.py` and `pipeline.py`.
4. Recognition is **data**: `vedetta/app/data/*.json` (signatures, brands, device kinds). Teaching it a new device usually needs no code (see [Development](DEVELOPMENT.md)).

## The rule of the layers

A module may import from its own layer or from a lower one, never from a higher one. `tests/check_structure.py` enforces it (and forbids import cycles), so the dependencies always point down:

- **layer 0**: `applog`, `assets`, `atomic`, `cyclestats`, `datafile`, `device_groups`, `eventbus`, `external`, `formatters`, `hardware`, `identity_changes`, `iface`, `integration_key`, `macaddr`, `macverdict`, `netutil`, `paths`, `procfs`, `quiet`, `runtime`, `sentinel`, `sse`, `studio_events`
- **layer 1**: `auth/`, `frontend_serving`, `i18n`, `inventory`, `lifecycle`, `linkview`, `macclassify`, `macidentity`, `maclayer`, `macpresence`, `networks/`, `pause`, `routedinv`, `storage/`, `twins`
- **layer 2**: `analysis/`, `cardlink`, `health/`, `recognition/`, `topology/`
- **layer 3**: `scan/`
- **layer 4**: `arpview`, `cardlink_cycle`, `ha/`, `heard_hold`, `identity_upkeep`, `inventory_view`, `maintenance`, `name_origin`, `newdevicewatch`, `old_macs`, `routedwatch`, `sentinel_view`, `state_cycle`, `state_support`, `state`
- **layer 5**: `export/`
- **layer 6**: `access`, `forwarded`, `ingress`, `routes/`
- **layer 7**: `main`

A few modules sit at another layer than their folder (for example `scan/dhcp.py` and `scan/mdns_listener.py` are base modules that import only the standard library); they are listed by name in `tests/check_structure.py`.

`main` is the top: it wires the routes and starts the service. Routes call everything below them and nothing but `main` calls a route.

## How one check of the network flows

1. `main.lifespan` starts the background work: it loads the history, starts the state loop, the nightly maintenance, the DHCP listener, the Home Assistant registry reader, the Bonjour listener, MQTT and the network-role watcher.
2. Every cycle `state_cycle.poll_once` loads the saved devices (`devices.yaml`), starts the ARP view and a response-time measurement, and asks `probe.probe_device` about every device in parallel.
3. `probe_device` asks the device's adapter (is it online?), adds what the earlier searches saved (`scan_info`), what Bonjour and DHCP remember and what Home Assistant knows, and decides the name, the brand and whether it is a phone. It returns one record; it only reads, it never changes anything on the network.
4. `state_cycle.settle` decides online or offline (a missed check is tolerated for a while), and `state_cycle.publish` stores the card and emits an event only if the card changed; the browsers receive it through server-sent events (see `sse.py`).
5. After the cycle: changed addresses are followed, duplicate phones merged, address conflicts reported, new devices announced, and the MAC layer (`maclayer.py`) records which MAC answered at which address. The MAC layer only records: nothing reads it yet.
6. A **deep search** (the button, or the night) is `scan/rescan.py`: it runs the deep profile of `pipeline.py` (ports, services, names, certificates), saves the result with its history, warns about ports that opened or closed, and applies a better name if one was found.

## Where to change what

| I want to… | Look at |
|---|---|
| teach it a device or a brand | `vedetta/app/data/signatures.json`, `brands.json`; the tests check it |
| change how a name or a brand is chosen | `scan/probe_names.py`, `recognition/naming.py`, `recognition/identity.py` |
| add or change a page of the web interface | `vedetta/app/frontend/` (ES modules in `js/`, the style in parts joined by `assets.py`), `routes/ha.py` |
| add an API route | `routes/` (one module per theme), wired in `main.py` |
| add or change a step of the search | `scan/flows.py` and `scan/pipeline_plan.py` (which steps run), `scan/pipeline_probes.py` (what each one does) |
| change what is exported for analysis | `export/` (`export_engine.py` is the entry, `anonymize.py` hides the personal data) |
| change what is saved | `storage/` (`history*.py` is the SQLite database, `devices_config.py` the device list) |

## Safety net

The functions that were restructured have a reference test that was generated from the code *before* the change (`tests/check_*_golden.py`, files in `tests/golden/`), so a change that alters their behaviour fails a test. `python tools/gate.py` runs all of them plus the complexity and structure checks. `python tools/readability.py` measures how easy the code is to read.

## Index of the modules

### (top level)

| module | what it is for |
|---|---|
| `access.py` | Who may use the app when it runs as a container of its own (Docker). |
| `applog.py` | The service's own log: a rotating file in the data folder (dashboard.log) and a short in-memory list of the latest entries, which the log page and the export read. |
| `arpview.py` | The view of the network that ARP gives: who answers at which address and with which MAC. |
| `assets.py` | The front-end of the /ha page, kept in several files. |
| `atomic.py` | The atomic write of a file: a temporary file in the same folder, then os.replace. |
| `cardlink.py` | The card -> MAC link (1.0 step P4): which MAC identifies a card, and on which network that MAC is seen. |
| `cardlink_cycle.py` | The step of the cycle that keeps the card -> MAC links (1.0 step P4); the cycle reads them through linkview (step P5). |
| `cyclestats.py` | How the check cycles go: a line in the log only when something is wrong (cycles chained by events, a slow cycle) and one summary an hour. |
| `datafile.py` | Reading of the JSON files shipped with the app (app/data/*.json: kinds of device, Home Assistant integrations, brand logos, product signatures). |
| `device_groups.py` | The groups of devices on the page and, inside the smart home group, the families. |
| `eventbus.py` | Delivery of events to the open browsers (and the MQTT bridge): who is listening, and a bounded queue for each. |
| `external.py` | The functions that reach the internet, and the add-on options that switch them off (config.yaml: internet_*; run.sh turns them into VEDETTA_INTERNET_*). |
| `formatters.py` | Small text and number formatting shared by the whole app: the length limit of a device name, which web page titles are worth showing (and which are noise), uptime rounded for display, and the quality labels of a Wi-Fi signal and of a LAN link speed. |
| `forwarded.py` | X-Forwarded-* in Docker mode, inside the app instead of uvicorn (discussion #81). |
| `frontend_serving.py` | Serving of the front-end of the /ha page: ha.css and the script from their parts, the modules one by one, and the static folder. |
| `hardware.py` | How big the computer is, for the defaults that cost something (the Flows record every question Vedetta asks). |
| `heard_hold.py` | Presence heard on the network (#125). |
| `i18n.py` | Internationalization: one folder per language in app/locales/<code>/ with one or more flat JSON files key -> text (server.json for the templates and Python, js.json for the browser). |
| `identity_changes.py` | Which changes of a card's identity are worth remembering (storage/history_identity.py). |
| `identity_upkeep.py` | Upkeep of the identity of the cards: what to do when the same device shows up with another address or another card. |
| `iface.py` | LAN network interface: from VEDETTA_IFACE, otherwise from the default routing (/proc/net/route, no external command: it also works with BusyBox). |
| `ingress.py` | Home Assistant ingress support (add-on). |
| `integration_key.py` | The key of the Home Assistant integration "Vedetta" (the two dashboard cards). |
| `inventory.py` | The single inventory (1.0 step P7): who is on the network, remembered, instead of the snapshot of the last ARP read. |
| `inventory_view.py` | What the guard of new devices sees (1.0 step P7): the inventory of the MAC layer instead of the snapshot of the last ARP read. |
| `lifecycle.py` | Why did the service restart? A small record of the run (tests/check_lifecycle.py): when it started, a heartbeat (time, memory, the longest delay of the event loop) and a mark when it stops cleanly. |
| `linkview.py` | The card -> MAC links as the cycle reads them (1.0 step P5): which stored link may be trusted now. |
| `macaddr.py` | Which MACs are a device: the one rule every entry point of a MAC follows (arp-scan, the neighbour table, DHCP, the router's table by SNMP, Home Assistant's registry, the MAC a probe reads). |
| `macclassify.py` | Single MAC layer, phase 2: what kind of MAC is this? Pure functions over the rows of ip_mac (no network, no database, no brand). |
| `macidentity.py` | Single MAC layer, phase 3: are two MACs the same physical device? Probabilistic record linkage (Fellegi-Sunter), pure functions, no brand. |
| `maclayer.py` | The single MAC layer, phase 1: what the network says about which MAC answers at which address, as plain observations. |
| `macpresence.py` | The presence of a linked card by its MAC (1.0 step P5). |
| `macverdict.py` | The single MAC verdict as the rest of the app reads it (1.0 step P2): what kind of MAC each one is (macclassify, over the last days of ip_mac), and (step P3) which addresses are contested by two MACs right now. |
| `main.py` | Entry point of the service: creates the FastAPI app, starts and stops the background work in the lifespan, and mounts the routes that live in routes/. |
| `maintenance.py` | Night-time maintenance of the service: at night (the hour follows the Home Assistant time zone) it runs the deep search again on the devices that were never analysed or not for a long time, and refreshes the table of manufacturer prefixes. |
| `name_origin.py` | Which MAC announced the name of a card: noted whenever the MAC behind the card says the very name the card carries (the rule is in recognition/name_owner.py). |
| `netutil.py` | Network helpers: the local network of the host (get_local_network: subnet and own address, on the interface chosen in iface) and filter_local_ips, which keeps only the addresses that belong to that network. |
| `newdevicewatch.py` | Watch for MACs never seen on the network: compares what the inventory shows (the ARP view of the cycle and the devices it confirms, 1.0 step P7: inventory_view) and DHCP with the known ones and warns once for each new one. |
| `old_macs.py` | A row of the new devices whose MAC the presence history saw behind a card that still exists, while that card answers now with another MAC, is probably an old MAC of that card: a laptop or a phone that changed its private MAC (#97, case 2, a trace of a laptop added again as a new device). |
| `paths.py` | Data paths and environment parameters: a single source of truth. |
| `pause.py` | Pause of the periodic check: when it ends, how long it was, and its survival to a service restart (pause.json). |
| `procfs.py` | Tolerant, lazy reading of the text tables the kernel exposes (/proc/net/route, /proc/net/arp, /proc/self/status). |
| `quiet.py` | Quiet time of a watched card (1.3, decision B): while it lasts, the card going away sends no "down" (sentinel: it waits, and goes out after the usual delay if the card is still away when the quiet ends) and is not "gone silent" in the summary of the night. |
| `routedinv.py` | The inventory by address of a network behind the router (1.0 step P11, decisions 1A and 2A): what one ping sweep of the network found, merged with what is already known of it. |
| `routedwatch.py` | The ping sweep of the networks behind the router (1.0 step P11, decision 1A): every ROUTED_SWEEP_S, and when the person presses «Scan network», each confirmed network seen through the router (not paused, at most a /22 as model.validate allows) gets one ping per address (networks.trial.sweep: the excluded ranges never). |
| `runtime.py` | Where Vedetta runs: as an app of Home Assistant (under the Supervisor) or as a container of its own (Docker, for Home Assistant Container), and the settings that change with it. |
| `sentinel.py` | Sentinel: which changes of the network become a message for the person, and when. |
| `sentinel_view.py` | The Sentinel at work (the rules are in sentinel.py): it is told what changed by the cycle (a card online/offline, a new device), and at the end of each cycle it sends what is ready. |
| `sse.py` | sse: moved out of main.py (see tools/split_module.py). |
| `state.py` | The shared state of the service: DeviceState keeps the card of every device and drives the periodic check. |
| `state_cycle.py` | The periodic check of DeviceState and its decisions: one cycle (probes, response times and the network table together, the results applied, what is gone forgotten, the housekeeping that follows), the loop that repeats it, and the online/offline decision of a checked device (settle, publish). |
| `state_support.py` | What DeviceState keeps and reports besides the cards, in four small parts: the activities in progress (scans and searches, kept here and not only in the browser that started them, so that after changing page the blinking LED and the search button are found as they were), who is online (presence), the MAC shadow jobs, and the numbers of the diagnostics for the export. |
| `studio_events.py` | The Studio's record of what Vedetta really does on the network (alpha): one small event for each question Vedetta asks a device and each message it hears, with the real times. |
| `twins.py` | Twin cards: one machine with an address on two networks (the router of the house and its leg on a VLAN, Home Assistant with an address on a VLAN) has two cards, one per address. |

### analysis/

| module | what it is for |
|---|---|
| `analysis/badges.py` | The badges of a card's icon. |
| `analysis/digest.py` | The summary of a window (the night, the last hours): what is NEW, what CAME BACK after a long absence, what went SILENT. |
| `analysis/quality.py` | The quality of a device's link, from what Vedetta already keeps: the response times (one average a minute, 7 days) and the presence segments (the holes of Vedetta off already cut out). |
| `analysis/recurrence.py` | How a device comes and goes over the last 30 days: seen once, occasional, recurring or stable. |
| `analysis/status.py` | Is a device identified, settling or under analysis? Phase 1: read-only, from the evidence card the app already builds (recognition/evidence.py); it sends nothing. |

### auth/

| module | what it is for |
|---|---|
| `auth/cli.py` | `vedetta-passwd`: sets the password of the page from the host, the way to reset a forgotten one (Docker mode). |
| `auth/header.py` | The login of a reverse proxy in front of Vedetta (Docker mode, off by default, discussion #81): a forward-auth service (Authelia, Authentik, oauth2-proxy, tinyauth...) logs the person in and the proxy passes the user name in a header. |
| `auth/passwords.py` | The password of the owner: its rules and its hash. |
| `auth/setup.py` | The first start: there is no password yet and the page asks to choose one, but only to whoever can read the log of the container. |
| `auth/store.py` | The password hash and the open sessions, on disk. |
| `auth/throttle.py` | The wait after wrong attempts (login and first setup: one Throttle each, they count apart). |

### export/

| module | what it is for |
|---|---|
| `export/anonymize.py` | Anonymisation of the export for analysis: only the copy inside the zip changes, never the live data. |
| `export/anonymize_audit.py` | AuditMixin: methods of Anonymizer that belong together (moved out of anonymize.py by tools/split_class.py). |
| `export/anonymize_patterns.py` | anonymize_patterns: moved out of anonymize.py (see tools/split_module.py). |
| `export/anonymize_registry.py` | anonymize_registry: the part of the Anonymizer that knows the real values (addresses, MACs, names, areas) and gives each one its placeholder. |
| `export/export_analysis.py` | export_analysis: build the enriched analysis state (state/analysis.json) for diagnosis and privacy. |
| `export/export_db.py` | export_db: how the export walks the text stored in a copy of the history database - every table, every column, every distinct text value - and masks it in place. |
| `export/export_engine.py` | The export for analysis, in two phases and for two readers. |
| `export/export_estimate.py` | export_estimate: moved out of export_engine.py (see tools/split_module.py). |
| `export/export_gather.py` | export_gather: moved out of export_engine.py (see tools/split_module.py). |
| `export/export_jobs.py` | The export of the window, as a job the window follows step by step: it is started, polled (which steps are done, what the check found), the person decides what could not be fixed, and the file is taken once. |
| `export/export_mask.py` | export_mask: moved out of export_engine.py (see tools/split_module.py). |
| `export/export_names.py` | Names the export for the developer must learn before masking, beyond the board and the registries (review of 19/11): - what a deep search read from the device itself (scan_info / scans.result_json): its UPnP, NetBIOS, ONVIF names, the name its local interface gives (ESPHome, Shelly, Sonos...), the nmap host name, and the name in its web page title or certificate when they look like a name; - the names the history database keeps for cards removed and for guests (mac_memory, known_macs, mac_takeover). |
| `export/export_zip.py` | Export for analysis: a zip file with the data needed to understand why a name, a brand or a category is wrong. |
| `export/inventory.py` | The inventory for the person: one row per card, as CSV or JSON, to keep, print or put in a spreadsheet. |
| `export/mac_shadow.py` | Shadow data per MAC: collected for analysis only, nothing here decides what a card shows. |
| `export/network_survey.py` | An optional extra section of the export for the developer. |
| `export/report_crypto.py` | Encrypted report: the zip is sealed with the maintainer's public key (data/report_key.pub). |

### ha/

| module | what it is for |
|---|---|
| `ha/analysis_view.py` | The state of every card (identified, settling, analysing) for the page. |
| `ha/card_data.py` | What the two Home Assistant cards of Vedetta show (the overview and the radar), in one answer: the same facts the page of the app uses, cut to what a card needs. |
| `ha/device_debug.py` | What debug mode shows for a device: the clues that decided its group, the candidates for its name, brand, mobile score, DHCP, roles, scan data and the registry/mDNS memory. |
| `ha/ha_data.py` | Data for the Home Assistant-style dashboard (/ha): inferred device type, compact format for the UI, summary, event log. |
| `ha/ha_entity_kinds.py` | The kind of a device as Home Assistant declares it: the domains and device classes of its entities (ha_registry "entity_classes") turned into a kind of data/device_kinds.json by data/ha_entity_kinds.json. |
| `ha/ha_notify.py` | The Sentinel's way out of the browser (step 3): what sentinel_view sends at the end of a cycle reaches Home Assistant. |
| `ha/ha_registry.py` | Home Assistant registry as a source of name, brand, model and area of the network devices. |
| `ha/ha_trackers.py` | The clients that a router integration of Home Assistant tracks on the network (UniFi, FRITZ!, MikroTik, nmap...), read from the states of Home Assistant. |
| `ha/ha_type_evidence.py` | ha_type_evidence: moved out of ha_data.py (see tools/split_module.py). |
| `ha/ha_type_text.py` | ha_type_text: moved out of ha_type_evidence.py (see tools/split_module.py). |
| `ha/ha_tz.py` | Time zone (and language) of Home Assistant. |
| `ha/ha_update.py` | Whether Home Assistant has a newer version of this add-on: the red dot on the menu button and the arrow in the menu. |
| `ha/health_page.py` | The network-health findings as the page draws them: who (the name and the IP of each device; the MAC only for a device that has no card, the one thing that tells it apart), what (the rule and its counts), when (first and last sight) and how many times. |
| `ha/health_view.py` | The network-health findings for the page and the log (health/). |
| `ha/identity_shift.py` | Who is behind a card: two different devices answering at the same address. |
| `ha/integration_install.py` | Puts the Home Assistant integration "Vedetta" (the two dashboard cards) into custom_components/vedetta of the Home Assistant configuration. |
| `ha/integration_link.py` | The Home Assistant integration "Vedetta" (the two dashboard cards): the discovery under the Supervisor, the copy in Docker. |
| `ha/integration_outdated.py` | The notice for an old Home Assistant integration "Vedetta" (the two dashboard cards), under the Supervisor. |
| `ha/mqtt_config.py` | mqtt_config: moved out of mqtt_ha.py (see tools/split_module.py). |
| `ha/mqtt_ha.py` | Publishes Vedetta's state over MQTT using Home Assistant's "device" discovery (homeassistant/device/<id>/config). |
| `ha/mqtt_payloads.py` | mqtt_payloads: moved out of mqtt_ha.py (see tools/split_module.py). |
| `ha/notify_queue.py` | The queue of the notifications (the Sentinel's way out, ha_notify): every message goes to the recipients in their order (the first, the second, the third...), each one after its wait ("delay_s") from the one before, whether the one before took it or not. |
| `ha/passive_service.py` | Reads the devices that Home Assistant sees (ha_trackers) while the function is on, keeps them (passive_store) and writes their presence into the history. |
| `ha/passive_view.py` | What the page shows of the devices that Home Assistant sees ("passive" devices): the cards in the same compact format as the devices Vedetta scans, and the list of the ones that can be adopted. |
| `ha/tracker_hold.py` | Presence held by Home Assistant (1.0.3). |

### health/

| module | what it is for |
|---|---|
| `health/detectors.py` | The detectors: one small pure function for each family of problem. |
| `health/engine.py` | The judge: it runs the detector of every rule that is not a draft and keeps the findings. |
| `health/matrix.py` | The matrix of the rules: loaded from matrix.json and checked in plain Python (no extra library). |
| `health/signals.py` | Signals derived from the history, in one place so that the app and the replay of the exports see the same thing. |

### networks/

| module | what it is for |
|---|---|
| `networks/activity.py` | The life of a network, for the panel «Networks»: how many cards it holds, how many are on now, and whether it went mute. |
| `networks/caps.py` | The judge of the functions of a network, for the panel «Networks»: what Vedetta sees of the devices of one network, function by function, and where each piece comes from. |
| `networks/host_read.py` | The one reader of what the host says about its network: the default route and its gateway (/proc/net/route), the interfaces with their VLANs and addresses (/sys/class/net, /proc/net/vlan/config). |
| `networks/legacy.py` | The cards that are already outside the main network (added by hand, or left from the network of before), and the addresses no card may have (K12). |
| `networks/model.py` | A network Vedetta may look at, and the check of one written by the person: validate() gives a Network or refuses it with a code (Rejected), and never fixes a value silently. |
| `networks/panel.py` | What the panel «Networks» shows of each network beyond its row of before: its name, its VLAN, how many cards are on, whether it went mute, and what Vedetta sees of it function by function (the judge, caps.py). |
| `networks/purge.py` | «Delete this network» (a written network): its cards in devices.yaml, the devices of Home Assistant adopted in it, every row of the history about it, the ignored devices of it (by MAC seen there or by an address of it: those ignored by name hold for every network and stay), the copies of its ignored cards (ignored_cards: also of those ignored by name, by their address) and its row in networks.json. |
| `networks/registry.py` | The networks Vedetta looks at now: the abstraction in front of the places that today ask the host for its network (netutil.get_local_network). |
| `networks/scope.py` | The one guard of the networks: to which confirmed network an address belongs, and which addresses of a list may be touched. |
| `networks/trial.py` | «Try and add»: a network the person is about to write, tried before it is saved (POST /api/networks/test). |

### recognition/

| module | what it is for |
|---|---|
| `recognition/brand_logo.py` | Logo of a brand, for the cards, the list and the device sheet. |
| `recognition/brands.py` | Device brands. |
| `recognition/evidence.py` | Evidence card: for a device, what decided its name, brand and group, how sure the app is (0-100) and which other hypotheses it rejected. |
| `recognition/identity.py` | Identity of a device in a single place: product brand, "mobile" and battery. |
| `recognition/name_owner.py` | Who announced the automatic name of a card, and does that name still describe the device behind the card? |
| `recognition/naming.py` | Device names. |
| `recognition/oui_update.py` | Update of the MAC prefix database from the public IEEE registries (MA-L 24 bit, MA-M 28 bit, MA-S 36 bit and the old IABs, 36 bit). |
| `recognition/roles.py` | Who does what on the network: gateway, DHCP server, DNS server, router, access point, Wi-Fi repeater, and which clients go through a repeater. |
| `recognition/same_device.py` | The one judgement of "are these two MACs the same device?". |
| `recognition/signatures.py` | Catalog of declarative product signatures (app/data/signatures.json). |
| `recognition/twins.py` | Twin cards: cards that look the same (same name, brand and type), like five Shelly called by their model. |
| `recognition/vendor_lookup.py` | Who made a network card, from its MAC address: the IEEE registry (a copy downloaded into the data folder wins over the one shipped with the app), private (random) addresses, and the brand and vendor resolution that the device cards use. |

### routes/

| module | what it is for |
|---|---|
| `routes/auth_routes.py` | The login pages of Docker mode (access.py lets them through without a session; under the Supervisor they answer 404). |
| `routes/bodies.py` | The body of a modifying request: a JSON dictionary or a 400, in one place (a body that was a list, a string or not JSON used to give a 500 with a traceback in the log). |
| `routes/brands.py` | Brand recognition API: rules created from the interface and update of the MAC prefix database from the web. |
| `routes/choices.py` | A type, family or finer kind chosen by hand must be one the page offers: the same check for a card (device_routes) and for a device only seen by Home Assistant (passive_routes). |
| `routes/device_routes.py` | The routes of the cards: add the devices found, check one again (presence, deep search), choose by hand (name, brand, type, the switches of the card), wake one (Wake-on-LAN), delete, ignore or forget one. |
| `routes/export_routes.py` | The export of the data for analysis (/api/export*): the file in one go, the estimate of the window, and the export as a job that is followed step by step and whose file is taken once. |
| `routes/flows.py` | API of the search flows: which functions (steps) each profile enables. |
| `routes/ha.py` | Home Assistant-style dashboard (/ha) and its JSON APIs (/api/ha/*). |
| `routes/ignored.py` | API of the ignored devices. |
| `routes/integration_routes.py` | The routes of the Home Assistant integration "Vedetta" (the two dashboard cards): GET /api/integration/cards and POST /api/integration/check. |
| `routes/mqtt.py` | Status and configuration API for MQTT publishing (GET/POST /api/mqtt). |
| `routes/network_routes.py` | The networks API, for the panel «Networks»: the main network (read from the host, never written) and the networks written by the person, with how many cards each holds; add, change (touch, state, excluded ranges) and remove. |
| `routes/passive_routes.py` | Routes of the devices that Home Assistant sees ("Networks seen by Home Assistant"): the switch, the reading, the list to choose from, the adoption, and the changes to an adopted device. |
| `routes/scan_routes.py` | scan_routes: moved out of main.py (see tools/split_module.py). |
| `routes/settings_routes.py` | settings_routes: moved out of main.py (see tools/split_module.py). |
| `routes/studio_routes.py` | The Studio (alpha): the read-only record of what Vedetta really does on the network (studio_events.py), for the Studio page. |

### scan/

| module | what it is for |
|---|---|
| `scan/adapters/generic.py` | Generic adapter: asks a device whether it answers on a TCP port, with no knowledge of any make. |
| `scan/adapters/ping.py` | Ping adapter (K1): asks a device only whether it answers an ICMP echo. |
| `scan/adapters/shelly_gen1.py` | Adapter for first-generation Shelly devices: reads /status and /settings over HTTP and returns what the device reports about itself. |
| `scan/adapters/shelly_gen2.py` | Second-generation Shelly devices (RPC API): tells whether the device runs on a battery, from the "devicepower:0" component of Shelly.GetStatus. |
| `scan/arpplan.py` | Which addresses the periodic check asks over ARP. |
| `scan/dhcp.py` | Passive DHCP listening: clients (phones included) broadcast their own name (option 12), the list of requested parameters (option 55, which has a characteristic order for each operating system - the principle behind Fingerbank fingerprints) and the vendor class (option 60) when they join the network or ask for a lease. |
| `scan/discovery.py` | Self-declaration protocols not covered by nmap/zeroconf, in pure Python. |
| `scan/flows.py` | Registry of the functions (steps) and profiles (sub-flows) of the search. |
| `scan/full_ports_plan.py` | The plan of the full port scan of a slow device, in the background: blocks of ports (each with its own limit, so a slow device never loses a whole run to one timeout), how many blocks a run may do, how long to wait after a block that timed out (a day, then two, four, seven: capped, as the retry of any background job), and when a card is due for the scan. |
| `scan/host_load.py` | host_load: the load of the system under the app, from the pressure stall information of the kernel (/proc/pressure/{cpu,io,memory}: the "some" line, average of the last 60 seconds), which any process may read. |
| `scan/httpcap.py` | HTTP answers of the devices on the network, read with a ceiling. |
| `scan/internet.py` | Outbound internet connectivity: public IP, double NAT, provider CGNAT. |
| `scan/latency.py` | Device response time, measured in the same check cycle. |
| `scan/localapi.py` | Documented local interfaces of the manufacturers, read-only and without credentials. |
| `scan/mdns_browsing.py` | The DNS-SD browsing shared by the search (scan_mdns) and by the continuous listener (mdns_listener): a browser that asks for the service types, one for every type seen, and the reading (SRV, TXT, A) of every instance that is announced. |
| `scan/mdns_listener.py` | Memory and continuous listening of Bonjour (mDNS) names, like the DHCP memory. |
| `scan/mdns_parse.py` | mdns_parse: moved out of scan_mdns.py (see tools/split_module.py). |
| `scan/pipeline.py` | Single search flow: independent functions (steps) enabled by profiles. |
| `scan/pipeline_plan.py` | pipeline_plan: moved out of pipeline.py (see tools/split_module.py). |
| `scan/pipeline_probes.py` | pipeline_probes: moved out of pipeline.py (see tools/split_module.py). |
| `scan/presence.py` | Whose answer is an ARP answer. |
| `scan/presence_confirm.py` | Confirm before saying offline (1.0.2). |
| `scan/probe.py` | Builds the card of ONE device (probe_device): asks its adapter, adds what the search, Bonjour, DHCP and Home Assistant know, decides name, brand and "mobile", and returns a single record. |
| `scan/probe_mobile.py` | Whether the device of a card is mobile (a phone, a tablet) or fixed (probe_device): a choice by hand wins, then the Home Assistant app, then the automatic score from the name, the services, the ports, the battery and how often it comes and goes. |
| `scan/probe_names.py` | probe_names: moved out of probe.py (see tools/split_module.py). |
| `scan/probe_record.py` | probe_record: the records that the stages of probe_device pass to each other (what is known about the device, how it is reached, the brand stage, the name, the product) and the builder of the final card record. |
| `scan/probe_web.py` | probe_web: moved out of probe.py (see tools/split_module.py). |
| `scan/ptr.py` | The name the configured DNS gives an address (#120): an ordinary reverse question (PTR) to the resolver of the host, never a packet to the device. |
| `scan/rescan.py` | Deep search of one device (rescan_device): runs the deep profile, saves the result and its history, compares the open ports with the previous scan and warns about the ones that changed, applies a better name, and for a slow device schedules the full port scan in the background (rescan_background.py). |
| `scan/rescan_background.py` | The full port scan of a slow device, in the BACKGROUND (schedule_full_ports): the deep search (rescan.py) covers only the targeted ports of such a device; this one runs afterwards, at a cautious pace and one at a time, adds the extra ports and reads their services. |
| `scan/router_arp.py` | The MACs of the networks behind the router, from the router itself: its ARP table through SNMP (scan/snmp.py), when the person wrote the router's address and a read-only community (settings.snmp_*). |
| `scan/scan_arp.py` | scan_arp: moved out of scanner.py (see tools/split_module.py). |
| `scan/scan_cert.py` | scan_cert: moved out of scanner.py (see tools/split_module.py). |
| `scan/scan_common.py` | scan_common: moved out of scanner.py (see tools/split_module.py). |
| `scan/scan_format.py` | scan_format: moved out of scanner.py (see tools/split_module.py). |
| `scan/scan_mdns.py` | scan_mdns: moved out of scanner.py (see tools/split_module.py). |
| `scan/scan_nmap.py` | scan_nmap: moved out of scanner.py (see tools/split_module.py). |
| `scan/scan_protocols.py` | scan_protocols: moved out of scanner.py (see tools/split_module.py). |
| `scan/scan_web.py` | scan_web: moved out of scanner.py (see tools/split_module.py). |
| `scan/scanner.py` | Front door of the network scans: it only re-exports what scan_common, scan_arp, scan_mdns, scan_cert, scan_nmap, scan_protocols, scan_web and scan_format define, so callers and tests keep writing scanner.name. |
| `scan/snmp.py` | A small SNMP v2c reader, read-only, for the router the person names, with the community the person writes: its ARP table and its own addresses. |
| `scan/touch_policy.py` | The touch policy: how much a device is contacted. |
| `scan/upnp_wan.py` | The address of the router on its internet side, asked to the router itself over UPnP (IGD): the only sure way to tell a double NAT. |
| `scan/wol.py` | Wake-on-LAN: standard magic packet (6 bytes of 0xFF + 16 repetitions of the MAC = 102 bytes) sent as a UDP broadcast. |
| `scan/work_time.py` | work_time: how long a deep search of one device really worked. |

### storage/

| module | what it is for |
|---|---|
| `storage/blocklist.py` | Ignored devices: they do not appear in searches nor in new-device alerts. |
| `storage/devices_config.py` | The list of monitored devices, saved in devices.yaml: load, add, update, set by hand (override), change of address, automatic name, scan info, remove. |
| `storage/firststart.py` | When Vedetta first started on this installation (first_start.json), for the notice of the first hours on the page. |
| `storage/health_hidden.py` | The health findings a person chose to hide (config/health_hidden.json). |
| `storage/history.py` | The database of the service (vedetta.db, SQLite): presence history, scans, known devices, the memory of MAC addresses and the MAC layer. |
| `storage/history_health.py` | HealthMixin: the findings of the network health (health/) kept on disk, so a restart does not lose the record of what was seen. |
| `storage/history_identity.py` | IdentityMixin: the history of what Vedetta called each card (name and brand), so the card can say «the name went from android-7f3a to Pixel of Anna on 12/11, from the Bonjour name». |
| `storage/history_known.py` | KnownMixin: methods of History that belong together (moved out of history.py by tools/split_class.py). |
| `storage/history_maclayer.py` | MacLayerMixin: the tables of the single MAC layer (moved out of history.py's class by design, see maclayer.py). |
| `storage/history_macs.py` | MacMemoryMixin: methods of History that belong together (moved out of history.py by tools/split_class.py). |
| `storage/history_presence.py` | PresenceMixin: methods of History that belong together (moved out of history.py by tools/split_class.py). |
| `storage/history_purge.py` | PurgeMixin: every row of the history that belongs to one written network, counted or deleted («delete this network», networks/purge.py). |
| `storage/history_routed.py` | RoutedMixin: the inventory by address of the networks behind the router (1.0 step P11, routedinv.py), kept on disk. |
| `storage/history_scans.py` | ScansMixin: methods of History that belong together (moved out of history.py by tools/split_class.py). |
| `storage/ignored_cards.py` | Copies of the cards the user ignored, so that «Restore» (Networks → Ignored devices) gives a card back as it was: its name, the choices made by hand and, under the same id, its history. |
| `storage/journal.py` | Event log beyond online/offline, for the level-based Log of /ha. |
| `storage/network_store.py` | The networks written by the person, beyond the main one (networks.json): read, checked, changed under one lock and written atomically. |
| `storage/newdevices.py` | New devices on the network: compares the MACs seen via ARP (and DHCP) with the already known ones, stored in the known_macs table of the SQLite history. |
| `storage/overlap.py` | Time overlap of presence sessions, to tell a MAC lent to several cards (shared) from one phone that moved to a new address (not shared). |
| `storage/passive_store.py` | The devices that Home Assistant sees and Vedetta does not scan ("passive" devices): the switch of the function, the last reading and the devices the user adopted. |
| `storage/removed_cards.py` | Copies of removed cards, indexed by the MACs that can bring them back. |
| `storage/settings.py` | User settings (config/settings.json): "alerts" = show the alerts (new open port, new device...); "poll_interval" = seconds between one check and the next (fixed values); "phone_hold_ha" = a silent phone that a router tracker of Home Assistant says is at home stays online (ha/tracker_hold.py, 1.0.3); "group_order" = the order of the groups on the page, the same on every device ([] = the default order, device_groups.TYPE_ORDER; 1.0.4); "ha_help_hidden" = Docker: the person ticked «Do not show again» in the window that explains how to connect Home Assistant (1.1); "tile_mac" = every card shows the MAC of its device under the address (the switch in the menu, off by default; 1.1.1). |
| `storage/starhint.py` | The one-time invitation to star the project on GitHub (config/star_hint.json). |
| `storage/userlang.py` | The language each Home Assistant user chose in the menu (config/user_lang.json). |

### topology/

| module | what it is for |
|---|---|
| `topology/edges.py` | The links «this card is behind that repeater» which the data already prove (topology, phase T0). |
| `topology/graph.py` | Topology, phase T1 (read-only): the links of every source put together. |

### frontend/ha (the page /ha)

The files of `js/` are ES modules: the page loads `js/app.js` and the browser follows the imports; each module imports what it uses of the others and exports what the others use, and `core.js` is the base (it imports nothing). `css/` is joined in name order into ha.css by `assets.py`.

| part | lines | what it is for |
|---|---|---|
| `js/about.js` | 37 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/alerts.js` | 243 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/app.js` | 45 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/core-menu.js` | 297 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/core-ui.js` | 222 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/core.js` | 304 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/debug.js` | 50 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/deep.js` | 171 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/export-vlan.js` | 109 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/export.js` | 279 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/filters.js` | 332 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/flows.js` | 188 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/group-fold.js` | 80 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/group-order.js` | 79 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/ha-help.js` | 52 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/ha-networks.js` | 197 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/health-card.js` | 279 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/health-model.js` | 70 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/health-sim.js` | 50 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/ignored.js` | 348 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/inventory.js` | 60 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/learning.js` | 30 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/live.js` | 283 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/log.js` | 169 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/more-attrs.js` | 257 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/more-edit.js` | 582 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/more-evidence.js` | 151 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/more-graph.js` | 145 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/more-info.js` | 106 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/more-month.js` | 71 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/more-quiet.js` | 88 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/net-gauge.js` | 147 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/net-icons.js` | 24 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/net-rotator.js` | 319 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/netpanel.js` | 498 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/network.js` | 60 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/new-devices.js` | 438 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/night.js` | 45 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/pause-place.js` | 15 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/settings.js` | 152 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/studio-card.js` | 89 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/studio-layout.js` | 120 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/studio-panel.js` | 150 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/studio.js` | 836 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/tile.js` | 378 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `js/update.js` | 51 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/10-base.css` | 180 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/11-components.css` | 191 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/12-motion.css` | 207 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/20-export.css` | 96 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/21-export-vlan.css` | 81 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/30-deep.css` | 52 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/40-network.css` | 553 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/42-health.css` | 103 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/50-tile.css` | 240 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/60-new-devices.css` | 87 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/61-night.css` | 14 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/62-ha-networks.css` | 43 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/63-netpanel.css` | 191 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/65-update.css` | 19 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/66-alerts.css` | 123 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/67-studio.css` | 297 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/68-studio-card.css` | 47 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/70-log.css` | 55 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/80-more-info.css` | 296 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/82-more-month.css` | 20 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/83-more-quiet.css` | 21 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |
| `css/84-ha-theme.css` | 10 | SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE |

