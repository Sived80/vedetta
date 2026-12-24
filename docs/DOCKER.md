# Vedetta in Docker (Home Assistant Container)

For Home Assistant **Container**, which has no App store. Same app, same image, with a login of its own. Home Assistant **OS** users: install the app instead ([Installation](INSTALLATION.md)), it needs no login and no Docker.

[← Back to the README](../README.md)

## What you need

- **Linux with Docker Engine** and Compose. A Raspberry Pi, a mini PC, a VM or an LXC container (Proxmox: unprivileged, with *nesting* on) are all fine.
- **On the same network as your devices.** Vedetta listens to the LAN itself (ARP, mDNS, DHCP), so it uses the host network.
- **VLANs: a network interface on each one, if you want their MACs.** Without one, Vedetta still sees a VLAN behind the router, by ping: MACs only where Home Assistant knows them, so fewer brands and phones. [Networks](NETWORKS.md)
- **Not supported:** Docker Desktop on Windows or macOS (its host network does not reach the LAN; Home Assistant Container does not support it either) and rootless Docker (its host network is not the LAN).

## Start

```bash
sudo mkdir -p /opt/vedetta && cd /opt/vedetta
sudo curl -fsSLO https://raw.githubusercontent.com/Sived80/vedetta/main/docker-compose.yml
sudo touch ha_token.txt && sudo chmod 600 ha_token.txt   # the Home Assistant token, see below (may stay empty)
sudo nano docker-compose.yml                             # the three lines marked EDIT
sudo docker compose up -d
sudo docker logs vedetta          # FIRST SETUP: ... One-time code, valid 60 minutes: ABCD-EFGH-JKLM
```

Open `http://<host>:8765`, type the code and choose a password (at least 15 characters; a sentence is easier to remember). Then press **Scan network**. Give it a day or two: phones sleep and names are announced now and then.

The code exists only in the log of the container, so only someone who can run Docker on the host can choose the password. It expires after 60 minutes (`docker restart vedetta` prints a new one) and works once.

**Forgot the password?** `docker exec -it vedetta vedetta-passwd` sets a new one and signs out every browser.

## Home Assistant

Vedetta reads names, brands, models and areas from Home Assistant, and sends your alerts through it. It needs an address and a **long-lived access token**:

1. **A user just for Vedetta.** In Home Assistant open your profile and turn on *Advanced mode* (the *Users* tab is hidden without it). Then *Settings → People → Users* tab *→ Add user*: name it *Vedetta*, choose a password, turn on **Local access only**, leave **Administrator off**, *Create*.
2. **Its token.** Log in as that user (a private window of the browser is the easiest way), open its profile → *Security* → *Long-lived access tokens* → *Create token*, name it *vedetta-docker*, and copy it: Home Assistant shows it only once.
3. **Give it to Vedetta.** On the Docker host paste the token in `ha_token.txt` (one line, next to `docker-compose.yml`), check `VEDETTA_HA_URL` (the address of Home Assistant, e.g. `http://192.168.1.10:8123`), then:

   ```bash
   sudo chown root:root ha_token.txt && sudo chmod 600 ha_token.txt
   sudo docker compose up -d
   ```

   The file must be owned by root: the container keeps no capability to read files of other users (if it cannot read it, the log says so).

**Is it connected?** On the page, the *Home Assistant* tile of the carousel at the top says it: green *Connected* with the number of its devices, grey *Not connected*, red *Token refused* or *No answer*; a tap on it shows these steps again. The page also opens them by itself after the login while Home Assistant is not connected (*Do not show again* stops that). In the log: `docker logs vedetta | grep "Home Assistant"` shows *Home Assistant connected: N devices*, or what went wrong.

The token reaches Vedetta as a Compose secret (`/run/secrets/ha_token`): it is not in the environment, so `docker inspect` does not show it, and it never appears in the log, on the page or in an export. `VEDETTA_HA_TOKEN_FILE` can point to another file.

A non-admin user is enough for everything but one switch: **Events in Home Assistant** (the `vedetta_*` events for automations) need an administrator's token, as Home Assistant allows only administrators to fire events. Notifications to your phone work without it.

## Vedetta inside a Home Assistant dashboard

*Settings → Dashboards → Add dashboard → Webpage*, with the address of Vedetta (`http://<host>:8765`). Vedetta lets only the addresses in `VEDETTA_FRAME_ANCESTORS` show it in a frame: put the address of Home Assistant there, as in the example.

- Home Assistant on **HTTPS** needs Vedetta on HTTPS too (a browser does not show an HTTP page inside an HTTPS one): use a reverse proxy, see below.
- The login inside the frame works when Home Assistant and Vedetta are on the **same host** (or the same domain behind a proxy); otherwise the browser keeps the session cookie away from the frame and the page asks the password each time. Open Vedetta in its own tab then, or see the optional setting below.

### Different sites: the session cookie in a frame (optional, off by default)

The session cookie is `SameSite=Lax`. A browser sends such a cookie into a frame only when Home Assistant and Vedetta are on the same *site* (the same registrable domain: `ha.example.com` and `vedetta.example.com` are, `192.0.2.10` and `vedetta.example.net` are not). If your two addresses are on different sites, the login in the frame does not stick. The simplest cure is to put both under one domain. If you cannot, `VEDETTA_COOKIE_SAMESITE=none` makes the session cookie `SameSite=None`:

```yaml
    environment:
      VEDETTA_FRAME_ANCESTORS: https://ha.example.com   # the precise HTTPS address of Home Assistant
      VEDETTA_COOKIE_SAMESITE: none                     # optional: not set means Lax, the safe default
```

Vedetta uses `None` only when **all** of this is true, and otherwise keeps `Lax` (the log says so once):

- the page is on **HTTPS** as Vedetta itself sees it: behind a reverse proxy this needs `X-Forwarded-Proto: https` from a proxy listed in `VEDETTA_TRUSTED_PROXIES`;
- the cookie is Secure (it is on HTTPS; `VEDETTA_COOKIE_SECURE=false` turns the option off);
- `VEDETTA_FRAME_ANCESTORS` names at least one precise `https://host[:port]` address (no wildcards, no paths).

The logout removes the cookie the same way. Nothing else changes: a request that changes something must still come from Vedetta's own page (the checks against requests from other sites stay as they are), and only the addresses in `VEDETTA_FRAME_ANCESTORS` may show Vedetta in a frame.

Limits of the browsers (at the time of writing: check yours):
- **Safari** blocks cookies of a frame on another site whatever the setting says: the login in the frame will not stick. Open Vedetta in its own tab.
- **Firefox** keeps such cookies apart for each site that shows the frame (Total Cookie Protection): they work inside that frame, but are not shared with a tab of Vedetta.
- **Chrome** accepts `SameSite=None; Secure` today, but its rules for cookies in frames may change.
- The language you pick is kept in a `Lax` cookie: in such a frame it is not remembered.

If this is too fragile for you, use the same domain, the login through the reverse proxy ([below](#login-through-the-reverse-proxy-forward-auth)), or the dashboard cards (no frame).

### The two cards (overview and radar)

**The easy way: give Vedetta the configuration folder of Home Assistant.** In `docker-compose.yml` remove the `#` from the line under `volumes:` and write the folder where your Home Assistant keeps `configuration.yaml`:

```yaml
      - /opt/homeassistant/config:/homeassistant
```

Then `docker compose up -d`. Vedetta copies the integration of the cards into `custom_components/vedetta` there, with its own address on the LAN and a key it makes once, and asks you (a notification in Home Assistant, if the token is set) to restart Home Assistant. After the restart, *Settings → Devices & services* shows Vedetta under *Discovered*: press *Add*, nothing to type. A new version of Vedetta brings a new copy by itself; if the address of Vedetta changes, the integration follows it at the next start of Home Assistant.

The folder must belong to root, as it usually does (the container keeps no capability to write files of other users: the log says so). Vedetta writes only its own folder `custom_components/vedetta`, never over a folder of another integration with the same name.

**The manual way**, without giving Vedetta that folder. The integration is in the image, under `/app/integration/vedetta`:

1. Make a key of at least 24 characters (`openssl rand -base64 32`), put it in a file and give it to Vedetta as the secret `integration_key` (`/run/secrets/integration_key`, or `VEDETTA_INTEGRATION_KEY_FILE`). Restart Vedetta.
2. Copy the folder into the configuration of Home Assistant: `docker cp vedetta:/app/integration/vedetta <config>/custom_components/vedetta`, then restart Home Assistant.
3. *Settings → Devices & services → Add integration → Vedetta*: the address of Vedetta and the key.

The key opens only the two paths of the cards (`/api/integration/…`); the rest of Vedetta still wants the login.

## Settings

| Variable | Default | What it does |
|---|---|---|
| `VEDETTA_HA_URL` | none | Address of Home Assistant, `http://host:8123` or `https://...`. Without it Vedetta works on its own. |
| `VEDETTA_HA_TOKEN_FILE` | `/run/secrets/ha_token` | File with the long-lived access token. |
| `VEDETTA_PORT` | `8765` | Port of the page. |
| `VEDETTA_BIND` | `0.0.0.0` | Address the page listens on (`127.0.0.1` behind a proxy on the same host). |
| `VEDETTA_FRAME_ANCESTORS` | none | Addresses allowed to show Vedetta in a frame (Home Assistant). |
| `VEDETTA_TRUSTED_PROXIES` | `127.0.0.1` | Reverse proxies (addresses or networks) whose `X-Forwarded-*` headers, and the login header below, are believed. |
| `VEDETTA_AUTH_HEADER` | none | The header in which a reverse proxy passes the user it logged in, e.g. `Remote-User`: see [Login through the reverse proxy](#login-through-the-reverse-proxy-forward-auth). |
| `VEDETTA_AUTH_USERS` | none | With `VEDETTA_AUTH_HEADER`: only these users (spaces or commas, case does not matter). Empty: every user the proxy lets through. |
| `VEDETTA_ALLOWED_HOSTS` | none | Host names you open Vedetta with, when they are not an IP address, `localhost` or a local name (`.local`, `.lan`, `.home.arpa`, `.internal`). Any other name gets *Host not allowed*: it protects from web pages that point a name of theirs to your LAN (DNS rebinding). |
| `VEDETTA_COOKIE_SECURE` | `auto` | `true` forces the Secure cookie (HTTPS only), `auto` follows the page. |
| `VEDETTA_COOKIE_SAMESITE` | `lax` | `none`: the session cookie works in a frame of another site. Only on HTTPS, with a Secure cookie and an `https://` address in `VEDETTA_FRAME_ANCESTORS`; otherwise it stays `lax`. See [Different sites](#different-sites-the-session-cookie-in-a-frame-optional-off-by-default). |
| `VEDETTA_IFACE` | automatic | Network interface to scan (e.g. `eth0`). |
| `VEDETTA_MQTT_HOST`, `_PORT`, `_USER` | none | MQTT broker (Vedetta publishes its devices with MQTT discovery). Password: `VEDETTA_MQTT_PASSWORD_FILE` or `/run/secrets/mqtt_password`. |
| `VEDETTA_INTERNET_PUBLIC_IP`, `_PATH`, `_MAC_DB`, `_UPDATE_CHECK` | `true` | Switch off one of the four functions that reach the Internet (see [Privacy](PRIVACY.md)). |
| `VEDETTA_NIGHT_HOUR` | `3` | Hour of the nightly maintenance. |
| `VEDETTA_LOG_LEVEL` | `info` | `debug`, `info`, `warning`, `error`. |
| `TZ` | `UTC` | Your time zone, for the times in the log. |

Every secret (`ha_token`, `mqtt_password`, `integration_key`) can also be given as a plain variable (`VEDETTA_HA_TOKEN`), but then `docker inspect` shows it: the log says so once. Prefer the file.

## Behind a reverse proxy (HTTPS)

Point the proxy to `http://<host>:8765`, keep the `Host` header (and write that name in `VEDETTA_ALLOWED_HOSTS`) and send `X-Forwarded-Proto`. If the proxy runs on another machine or in a container, write its address in `VEDETTA_TRUSTED_PROXIES`: only then Vedetta believes the scheme and the client address it sends (the wait after wrong passwords is counted per client address). On HTTPS the session cookie becomes `__Host-vedetta_session`, Secure. HSTS is for the proxy to send.

Without HTTPS a browser sends the session cookie of Vedetta to every service of the same host, on any port (cookies do not tell ports apart): another web app on that machine could read it. HTTPS behind a proxy avoids it.

Do not expose Vedetta to the Internet: it is a map of your home network. Use a VPN to reach it from outside.

## Login through the reverse proxy (forward auth)

If a reverse proxy already logs you in to all your services (forward auth with Authelia, Authentik, oauth2-proxy, tinyauth...), Vedetta can
take the user from the proxy instead of asking its own password. Off unless you set `VEDETTA_AUTH_HEADER`.

```yaml
    environment:
      VEDETTA_AUTH_HEADER: "Remote-User"          # the header your forward-auth service fills (table below)
      VEDETTA_TRUSTED_PROXIES: "172.30.0.10"      # EDIT: the address the proxy connects from (see below)
      VEDETTA_ALLOWED_HOSTS: "vedetta.example.org"
      # VEDETTA_AUTH_USERS: "alice"               # optional: only these users (case does not matter)
```

| Forward-auth service | Header |
|---|---|
| Authelia, tinyauth | `Remote-User` |
| Authentik | `X-authentik-username` |
| oauth2-proxy | `X-Auth-Request-User` (with `--set-xauthrequest`) or `X-Forwarded-User` (with `--pass-user-headers`) |

Cloudflare Access (`Cf-Access-Authenticated-User-Email`) works the same way, but only if Access protects every path of the tunnel: a path
it does not protect passes a header the browser wrote. Cloudflare itself recommends checking its signed token, which Vedetta does not do.

How Vedetta treats it:

- **Only from the proxy.** The header counts only when the connection itself comes from an address in `VEDETTA_TRUSTED_PROXIES`: the
  address that opened the connection, not one written in `X-Forwarded-For`. From anywhere else it is ignored (the log says it once per
  address) and the normal login answers.
- **No start on a risky configuration.** With `VEDETTA_AUTH_HEADER` set, Vedetta does not start unless `VEDETTA_TRUSTED_PROXIES` is written
  (addresses or networks, no `*`, no `0.0.0.0/0`) or it listens on loopback only (`VEDETTA_BIND: "127.0.0.1"`, for a proxy on the same
  host). A header that every request may carry anyway (`User-Agent`, `Accept-*`, `X-Forwarded-For`...) is refused as the login header.
  The mode also needs the start of the image (`docker-run.sh`): with a `command:` or `entrypoint:` that does not run `/docker-run.sh` it is refused, because
  uvicorn could then take the client from `X-Forwarded-For` before Vedetta sees who connected. `docker logs vedetta` says why.
- **No session of its own.** The header is checked at every request, so logging out at the proxy, or removing a user there, takes effect
  at once. The menu has no *Sign out* then: sign out at the proxy.
- **The password stays.** A request without the header (the proxy bypassed, or misconfigured) gets the normal login, and `vedetta-passwd`
  still resets the password: nobody is locked out.
- Every change must still come from the page of Vedetta itself (Origin and the page header), and only your host names are answered.

**The address of the proxy.** Write the address Vedetta sees, which is not always the one you expect: with Vedetta on the host network and
the proxy in a container, Vedetta sees the address of the proxy container on its Docker network, not the gateway of that network. Give the
proxy a fixed address there (`ipv4_address` in Compose) and write that one. A whole network is accepted too, but then every container on it
could write the header: use a network that only the proxy is on. When the header is ignored, the log line names the address that sent it.

**The proxy must remove the header the browser sends.** Otherwise anyone could type `Remote-User: alice` and the proxy would pass it on
when the forward-auth service does not set it. Traefik (`authResponseHeaders`) and nginx (`proxy_set_header` after `auth_request_set`)
replace the header with the value of the forward-auth service. In Caddy, remove it before `forward_auth` (`request_header -Remote-User`)
and copy it back with `copy_headers`. Whatever the proxy: try it once with `curl -H 'Remote-User: someone' https://vedetta.example.org/`
from another machine, without logging in: you must get the login of the proxy, not Vedetta.

## Update

```bash
cd /opt/vedetta
nano docker-compose.yml          # the new version in the image line, e.g. ghcr.io/sived80/vedetta:1.3.2 (tools inside: the FROM line)
docker compose pull && docker compose up -d
```

Vedetta never updates itself. It asks GitHub for the latest release every 12 hours and shows a red dot on the menu when there is one (`VEDETTA_INTERNET_UPDATE_CHECK: "false"` switches the question off). A fixed version in the image line is on purpose: an update is something you choose, not something that happens at a restart. From 1.2.2 `ghcr.io/sived80/vedetta:latest` also names the newest stable release (never a test build), for those who prefer it; automatic updaters of `latest` are still not recommended.

Every image is built and signed on GitHub from the tagged commit. Anyone can check it:

```bash
gh attestation verify oci://ghcr.io/sived80/vedetta:1.3.2 -R Sived80/vedetta
```

## Tools inside the image

By default the container installs Nmap, its scripts and arp-scan from Alpine Linux at its first start: that start needs the Internet, and their versions are not fixed by the signed image. To have them inside instead, `docker-compose.yml` already holds a small image of your own built on the published one: put a `#` before the line `image: ghcr.io/sived80/vedetta:…`, remove the `#` from the six lines under it (`image: vedetta-tools` … `RUN apk add …`), then:

```bash
docker compose up -d --build
```

Vedetta then finds the tools and downloads nothing; every start writes their versions in the log (`Network tools: nmap …, nmap-scripts …, arp-scan …`). To update, change the version in the `FROM` line and run the same command again. Keep that image for yourself: the licences of the tools ([notices](../THIRD_PARTY_NOTICES.md)) are why the published image does not carry them. To pin the base by its digest too, write `FROM ghcr.io/sived80/vedetta:1.3.2@sha256:<digest>` (`docker buildx imagetools inspect ghcr.io/sived80/vedetta:1.3.2` shows it).

## Backup and removal

Everything Vedetta knows is in `./data`: the devices, their history, the settings and the hash of the password. Back up that folder (it is not part of a Home Assistant backup) and keep it private. To remove Vedetta: `docker compose down`, then delete the folder.

## Security

What the example `docker-compose.yml` does, and why:

- **A login on every page and every call.** No default password: the first one is chosen with the one-time code of the log. Passwords are stored as a scrypt hash (the parameters OWASP recommends), sessions as a digest (a copy of `./data` cannot open one), 12 hours without use or 30 days at most; a new password closes them all. One password check at a time: after five wrong ones from an address each attempt waits longer, up to 15 minutes; all addresses together are slowed down too, but at most 30 seconds, so nobody can keep you out. Only host names of your network are answered (no DNS rebinding).
- **Or the login of your reverse proxy**, if you set `VEDETTA_AUTH_HEADER`: believed only from the addresses in `VEDETTA_TRUSTED_PROXIES`, checked at every request, no start on a configuration that would let anyone write the header ([details](#login-through-the-reverse-proxy-forward-auth)).
- **Requests from other sites are refused.** Every change must come from the page of Vedetta itself (Fetch Metadata and Origin, plus a header a form of another site cannot send). Cookies are HttpOnly and SameSite (`Lax`, unless you turn on `VEDETTA_COOKIE_SAMESITE=none`).
- **Network capabilities only.** `cap_drop: ALL`, then just `NET_RAW` (ping, ARP, nmap) and `NET_BIND_SERVICE` (the passive DHCP listener on port 67). No privileged mode, no Docker socket, `no-new-privileges`. The process runs as root inside the container because Nmap and arp-scan are installed when the container starts (their licences keep them out of the published image), but that root has none of the powers of the host's root.
- **The host network**, because a network scanner must see the LAN: ARP, mDNS, DHCP and SSDP do not cross Docker's own networks. Vedetta only watches: it never logs in to a device and never tries a password.
- **Secrets in files**, not in variables. Nothing is sent anywhere but the four Internet functions listed in [Privacy](PRIVACY.md), each one switchable off; no telemetry.
- `/healthz` answers only inside the container (the healthcheck of Compose).

Found a problem? [Report it privately](../SECURITY.md).
