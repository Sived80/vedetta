# Troubleshooting

Why a device may look wrong in the first hours, and what to try when something does not work.

[← Back to the README](../README.md)

## Give Vedetta 24 hours before you judge it
> Right after the install it only knows what it could see in the first minutes: addresses, and the few names that were already announced. **Most of what makes it good needs time**, and wrong or empty results in the first hours are expected, not a bug:
> - phones sleep and answer only when they wake up, and so do many smart devices;
> - names, models and services are *announced* by the devices now and then (Bonjour, DHCP): Vedetta remembers them as they arrive;
> - who comes and goes (the presence history) is what tells a phone with a changing MAC address from a fixed device;
> - the **deep search** (the badge on the arrow next to *Scan network* says how many devices still need it) also runs by itself every night at 03:00 (another hour with the `night_hour` option).
>
> So please **leave it installed, running and with the machine switched on for at least 24 hours (48 is better)** before you decide a device is wrong or open an issue, and press the deep search once.
>
> *Why this is written so loudly:* Vedetta is a one-person project made in spare time. Many reports arrive minutes after the first installation, about devices that simply had not had time to be learned, and answering them takes the time needed to fix the real mistakes. If a device is still wrong after a day, that is exactly the report that helps: use [the issue form](https://github.com/Sived80/vedetta/issues/new/choose) and attach the encrypted export.

## Something not working?

| What you see | What to try |
|---|---|
| Vedetta is not in the sidebar | Open the app page → **Info** tab → switch on **Show in sidebar**. |
| Option B: no **Local apps** section | Check the path is exactly `addons/vedetta/config.yaml`, then **⋮ → Check for updates** again. |
| `\\homeassistant.local` does not open | Use the IP address of Home Assistant, and check that **Samba share** is started. |
| The page opens but no devices appear | Open the app's **Log** tab. If you have several network cards, set the `interface` option (for example `enp0s18`). |
| A card is offline while another device answers at its address | A card follows the MAC of its device, not the address: it waits for its own device. If the new one replaced it, open the card and press **This is a new device**: the button appears when the card is tied to its device and the new one has answered for 10 minutes. |
| The Engine room is not on the home page | It starts off on a computer under the minimum of Home Assistant (2 GB of memory, 2 processors): turn it on in the menu, *General → Organise*. Off, the card is the plain log. |
| A phone goes offline and back every few minutes | A phone saving battery answers only now and then. Once it has come back three times from a short silence, Vedetta keeps it online through silences like those, up to 10 minutes; a longer absence is still told, from the moment it was last seen. |
| An iPhone is called *Apple mobile* | Phones with a private Wi-Fi address announce nothing. Set the name once by hand and it stays. |
| After an update something looks old | Press <kbd>Ctrl</kbd> + <kbd>F5</kbd> in the browser. |
| *Networks seen by Home Assistant* shows no devices | Your router integration in Home Assistant must track the clients, and they must not be in Vedetta already. See [Networks seen by Home Assistant](HA_NETWORKS.md#if-it-does-not-work). |
