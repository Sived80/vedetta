# Third-party notices

Vedetta itself is released under the [GNU GPL version 3](LICENSE) with the additional terms in [NOTICE](NOTICE)
(versions up to 1.0.3: MIT). It uses the components below, each under
its own license. None of them is modified, and none of the programs in the last two sections is included
in this repository.

## Python libraries

Installed with `pip` when the app image is built (`vedetta/requirements.txt`). The first table lists the
versions pinned there (a test keeps it equal to that file); the second, what they pull in, whose versions follow
the packages above. Licenses were read from the installed packages.

| Package | Version | License |
|---|---|---|
| fastapi | 0.165.0 | MIT |
| opentelemetry-api (pulled in by fastapi, pinned) | 1.45.3 | Apache-2.0 |
| uvicorn (with the "standard" extras) | 0.55.0 | BSD-3-Clause |
| httpx | 0.29.0 | BSD-3-Clause |
| PyYAML | 6.0.4 | MIT |
| Jinja2 | 3.1.6 | BSD-3-Clause |
| zeroconf | 0.154.0 | LGPL-2.1-or-later |
| paho-mqtt | 2.2.0 | EPL-2.0 OR BSD-3-Clause |
| PyNaCl | 1.6.2 | Apache-2.0 (the wheels include libsodium, ISC) |
| tzdata | 2026.6 | Apache-2.0 |
| websockets | 17.4 | BSD-3-Clause |

| Pulled in | License |
|---|---|
| starlette, click, httpcore, idna, MarkupSafe, pycparser, python-dotenv | BSD-3-Clause |
| pydantic, pydantic-core, annotated-types, annotated-doc, typing-inspection, anyio, h11, httptools, ifaddr, watchfiles | MIT |
| cffi | MIT-0 |
| uvloop | MIT OR Apache-2.0 |
| opentelemetry-api | Apache-2.0 |
| certifi | MPL-2.0 |
| typing_extensions | PSF-2.0 |

`zeroconf` (LGPL) and `certifi` (MPL) are used as installed, unmodified libraries. All the licenses above
(for paho-mqtt, its BSD-3-Clause option) are compatible with the GNU GPL version 3.

## Bundled data and code

- **MAC vendor names** (`vedetta/app/data/oui-ieee.txt`): generated from the public registries published by the
  IEEE Registration Authority (MA-L, MA-M, MA-S and IAB, <https://standards-oui.ieee.org/>) with
  `tools/update_oui.py`. Names are cleaned only for case and HTML entities.
- **Brand logos** (`vedetta/app/static/ha/logos/`, table in `vedetta/app/data/brand_logos.json`): silhouettes cleaned
  by `tools/update_logos.py` from [Simple Icons](https://simpleicons.org) (CC0-1.0) and from
  [Dashboard Icons](https://github.com/homarr-labs/dashboard-icons) (Apache-2.0,
  <https://www.apache.org/licenses/LICENSE-2.0>, modified: reduced to a single-colour shape). The logos remain
  trademarks of their owners and are shown only to identify the brand of a device, with no claim of affiliation.
- **Icons** (`vedetta/app/static/ha/icons.js`): path data from
  [Material Design Icons](https://pictogrammers.com/library/mdi/) by Pictogrammers, licensed under the
  Apache License 2.0 (<https://www.apache.org/licenses/LICENSE-2.0>).

## Programs run by the app (not included)

- **Nmap** and **arp-scan** are installed from the Alpine Linux package repository by your own Home Assistant
  (in Docker, by your own container) when the app starts. Vedetta runs them as separate programs and reads their output. They are not part of
  this repository and not part of the published image. Nmap is covered by the
  [Nmap Public Source License](https://nmap.org/npsl/); arp-scan by the GNU GPL.
- The app image is built on the Home Assistant base image
  (<https://github.com/home-assistant/docker-base>).

## Trademarks

Brand and product names (Home Assistant, Shelly, Tasmota, Apple, Google, Sony, Proxmox and others) are used
only to describe the devices Vedetta recognizes. Vedetta is an independent project and is not affiliated
with, or endorsed by, any of them.
