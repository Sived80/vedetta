# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Names shared by the files of the integration."""

DOMAIN = "vedetta"
CONF_HOST = "host"
CONF_PORT = "port"
CONF_KEY = "key"
CONF_URL = "url"
STATIC_URL = "/vedetta_static"          # where Home Assistant serves the files of the cards: STATIC_URL/<version>/<file>
CARDS_JS = "vedetta-cards.js"           # the module that defines both cards
APP_ID_PREFIX = "app_"                  # unique id of the entry of an app of the Supervisor: "app_" + its slug (no secret in it)
DOCKER_ID = "vedetta_docker"            # unique id of the one entry of Vedetta in Docker, found by itself or written by hand
VERSION_HEADER = "X-Vedetta-Integration-Version"   # the installed version of this integration, sent to the app with each request
TIMEOUT_S = 10
CACHE_S = 5                             # several cards on one screen share one answer of the app
LINK_FILE = "link.json"        # written by Vedetta in Docker next to this integration: its address and the key (Docker discovery)
