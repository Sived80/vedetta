# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The Home Assistant integration "Vedetta" (the two dashboard cards): the discovery under the Supervisor, the copy in Docker.

Under the Supervisor the app only announces: announce() tells the Supervisor "service vedetta, at 127.0.0.1:<port>, with this key"
(discovery), and Home Assistant shows Vedetta among the discovered integrations (Settings > Devices & services); the person presses
Configure, nothing to type. The app does NOT write the configuration of Home Assistant (config.yaml maps no folder of it): the files of the
integration are copied by the separate app "Vedetta cards" (vedetta_cards/, started by hand once), with the code of ha/integration_install.py.
In Docker there is no Supervisor. When the configuration of Home Assistant is mounted at /homeassistant (one line of the compose file):
docker_link() copies the integration there with the same installer and writes LINK_FILE next to it, the address of Vedetta on the LAN and
the key; the integration reads it at the start of Home Assistant and offers Vedetta as discovered, so the person only presses Configure. When
the copy is new or changed, one persistent notification asks to restart Home Assistant (the same id every time). Without the mount nothing
is done (DOCKER.md explains the manual way).
Nothing here commands a device: it only talks to the Supervisor and Home Assistant, and (Docker, opt-in) writes the integration's own folder."""
import asyncio
import os
from pathlib import Path

from .. import i18n, integration_key, netutil, runtime
from ..applog import logger
from . import ha_notify, ha_registry
from .ha_update import SUPERVISOR_URL
from .integration_install import DOMAIN, HA_CONFIG, SOURCE, install

NOTIFICATION_ID = "vedetta_integration"
TIMEOUT_S = 10
ANNOUNCE_DELAYS_S = (5, 30, 120, 600)                   # the first try once the server listens, then again if the Supervisor is busy
OWN_WAIT_S, OWN_TRIES = 10, 30                          # Docker: the own address is known after the first reading of the network
_task: asyncio.Task | None = None


def docker_link(source: Path = SOURCE, config: Path = HA_CONFIG, own: str | None = None, port: str | None = None) -> str:
    """Docker: install() into the mounted configuration, with the link for the integration (address http://<own>:<port>, the key). The
    answer of install(), "not_writable" when the folder cannot be written by the container, "failed" for any other error of the disk."""
    key = integration_key.key()
    link = {"url": "http://%s:%s" % (own, port), "key": key} if own and port and key else None
    try:
        return install(source, config, link=link)
    except PermissionError:
        return "not_writable"
    except OSError as exc:
        logger.warning("Home Assistant integration: the copy failed (%s: %s)", type(exc).__name__, exc)
        return "failed"


def notification(lang: str | None) -> dict:
    """The persistent notification that asks to restart Home Assistant once."""
    tr = lambda key: i18n.translate(i18n.normalize(lang), key)      # noqa: E731
    return {"type": "call_service", "domain": "persistent_notification", "service": "create",
            "service_data": {"notification_id": NOTIFICATION_ID, "title": tr("integration.restart_title"), "message": tr("integration.restart_message")}}


def discovery_body(port: int, key: str) -> dict:
    return {"service": DOMAIN, "config": {"host": "127.0.0.1", "port": port, "key": key}}


async def announce(port: int, key: str, token: str) -> bool:
    """One discovery message to the Supervisor; True when it took it."""
    import httpx
    async with httpx.AsyncClient(timeout=TIMEOUT_S) as client:
        reply = await client.post(SUPERVISOR_URL + "/discovery", json=discovery_body(port, key), headers={"Authorization": "Bearer " + token})
    if reply.status_code >= 400:
        logger.warning("Home Assistant integration: the Supervisor refused the discovery (%s %s)", reply.status_code, reply.text[:200])
        return False
    return True


async def _announce_until_taken() -> None:
    key, token, port = integration_key.key(), ha_registry.token(), os.environ.get("VEDETTA_PORT", "")
    if not (key and token and port.isdigit()):
        logger.warning("Home Assistant integration: not announced (key, token or port missing)")
        return
    for delay in ANNOUNCE_DELAYS_S:
        await asyncio.sleep(delay)
        try:
            if await announce(int(port), key, token):
                logger.info("Home Assistant integration: announced to the Supervisor")
                return
        except Exception as exc:          # the Supervisor busy at boot: try again later
            logger.info("Home Assistant integration: discovery not sent yet (%s: %s)", type(exc).__name__, exc)


async def _ask_restart() -> None:
    try:
        await ha_notify.send([notification(i18n.system_language())])
    except Exception as exc:          # Home Assistant down or refusing: the log keeps the reason, the next start asks again
        logger.warning("Home Assistant integration: restart notice not sent (%s: %s)", type(exc).__name__, exc)


async def _run_docker() -> None:
    for _ in range(OWN_TRIES):              # the own address comes with the first reading of the network, a few seconds after the start
        if netutil.last_own:
            break
        await asyncio.sleep(OWN_WAIT_S)
    result = await asyncio.to_thread(docker_link, own=netutil.last_own, port=os.environ.get("VEDETTA_PORT", "8765"))
    if result == "not_writable":
        logger.warning("Home Assistant integration: %s cannot be written by the container (it must belong to root): copy it by hand (DOCKER.md)", HA_CONFIG)
        return
    logger.info("Home Assistant integration: %s", result)
    if result in ("installed", "updated"):
        await _ask_restart()


def start() -> None:
    """Under the Supervisor: discovery. In Docker, with the configuration of Home Assistant mounted: copy, link, notice. In the background
    (the start of the app does not wait)."""
    global _task
    if _task and not _task.done():
        return
    if runtime.is_docker():
        if HA_CONFIG.is_dir():
            _task = asyncio.create_task(_run_docker())
        return
    _task = asyncio.create_task(_announce_until_taken())


async def stop() -> None:
    if _task:
        _task.cancel()
