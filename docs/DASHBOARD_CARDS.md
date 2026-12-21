# Dashboard cards

Two cards for your Home Assistant dashboards, from version 1.3.0. Nothing from the Marketplace (formerly HACS), nothing to download.

[← Back to the README](../README.md)

| Card | What it shows |
|---|---|
| **Vedetta overview** | Devices online and offline, your networks, devices offline now, new devices, average latency and the latest events. |
| **Vedetta radar** | Every device around its network, as on the radar of Vedetta. Tap a device for its details. |

They follow your theme and your language (the six of Vedetta), and the size you give them in the sections view.

## Install them (Home Assistant app)

1. In the app store (the same repository as Vedetta) install, or update, the small app **Vedetta cards**. It only copies a small integration into Home Assistant.
2. Press **Start** once. It does not run at boot and stops by itself after a few seconds. Then **restart Home Assistant** (*Settings → System → Restart*).
3. *Settings → Devices & services*: **Vedetta** is under *Discovered*. Press **Add**. Nothing to type: the address and the key come from the app.
4. Edit a dashboard, **Add card**, search **Vedetta**: both cards are there.

## Install them (Docker)

Give Vedetta the configuration folder of Home Assistant with one line in `docker-compose.yml`, restart Home Assistant once, then press **Add** under *Discovered*, as above. Without that folder there is a manual way with a key. Both are in the [Docker guide](DOCKER.md#the-two-cards-overview-and-radar).

## Options

Each card has its editor (the pencil when you edit the dashboard).

| Card | Options |
|---|---|
| Overview | **Title** · **Compact** · **Blocks**: show, hide and order counters, networks, offline now, new devices, latency, latest events |
| Radar | **Title** · **Device names**: when they fit, always, only on tap · **Legend** |

In YAML they are `type: custom:vedetta-overview-card` and `type: custom:vedetta-radar-card`.

## If something does not work

| You see | What to do |
|---|---|
| Vedetta is not under *Discovered* | Restart the Vedetta app, then Home Assistant once more: the app announces itself at every start. In Docker, the manual way of the [Docker guide](DOCKER.md#the-two-cards-overview-and-radar). |
| A notice "Vedetta: update the Vedetta cards app" | The integration in Home Assistant is older than Vedetta. Update **Vedetta cards**, press **Start** once, restart Home Assistant. The notice is shown at most once a day. |
| "Vedetta is not configured" | The integration is not added yet: step 3 above. |
| "Vedetta does not answer." | Vedetta is stopped or restarting. The card comes back by itself when Vedetta answers. |
| "Vedetta refused the key of the integration." | Remove the Vedetta integration and restart the Vedetta app: it is under *Discovered* again. In Docker, manual way: the same key on both sides. |

The cards use only two paths of Vedetta (`/api/integration/…`), with a key made by the app: one reads what they show, the other is *Check now* (one check of the network, as the button in Vedetta). Nothing leaves your network.
