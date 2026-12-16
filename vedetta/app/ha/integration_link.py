# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The Home Assistant integration "Vedetta" (the two dashboard cards), brought by the app itself: no HACS, no file to copy by hand.

Under the Supervisor, at every start:
1. install(): the integration shipped in the image (/app/integration/vedetta) is copied into the configuration of Home Assistant
   (custom_components/vedetta; the folder is mapped by `map: homeassistant_config` in config.yaml). Only when it is missing or different,
   and never over a folder of another integration that happens to have the same name. The copy is made in a hidden folder next to it and
   then swapped in, so Home Assistant never reads half a copy.
2. When the copy is new or changed, Home Assistant loads it only after a restart: one persistent notification says so, in the language of
   the person (the same id every time: a second start does not add a second one).
3. announce(): the app tells the Supervisor "service vedetta, at 127.0.0.1:<port>, with this key" (discovery). Home Assistant then shows
   Vedetta among the discovered integrations (Settings > Devices & services); the person presses Configure, nothing to type.
Nothing here commands a device: it only writes the integration's own folder and talks to the Supervisor and Home Assistant.
In Docker there is no Supervisor. When the configuration of Home Assistant is mounted at /homeassistant (one line of the compose file):
docker_link() copies the integration there as above and writes LINK_FILE next to it, the address of Vedetta on the LAN and the key; the
integration reads it at the start of Home Assistant and offers Vedetta as discovered, so the person only presses Configure. Without the
mount nothing is done (DOCKER.md explains the manual way)."""
import asyncio
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from .. import i18n, integration_key, runtime
from ..applog import logger
from . import ha_notify, ha_registry
from .ha_update import SUPERVISOR_URL

DOMAIN = "vedetta"
SOURCE = Path(__file__).resolve().parent.parent.parent / "integration" / DOMAIN
HA_CONFIG = Path(os.environ.get("VEDETTA_HA_CONFIG_DIR", "/homeassistant"))
OURS = "https://github.com/Sived80/vedetta"            # the documentation link of our manifest: a folder without it is someone else's
NOTIFICATION_ID = "vedetta_integration"
TIMEOUT_S = 10
ANNOUNCE_DELAYS_S = (5, 30, 120, 600)                   # the first try once the server listens, then again if the Supervisor is busy
LINK_FILE = "link.json"                                 # Docker: the address of Vedetta and the key, for the integration (not part of the copy)
OWN_WAIT_S, OWN_TRIES = 10, 30                          # Docker: the own address is known after the first reading of the network
_task: asyncio.Task | None = None


def tree_digest(folder: Path) -> str:
    """One fingerprint of every file of a folder (names and bytes; caches left out): equal fingerprints = the same integration."""
    h = hashlib.sha256()
    for f in sorted(p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.relative_to(folder).as_posix() != LINK_FILE):
        h.update(f.relative_to(folder).as_posix().encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()


def _is_ours(folder: Path) -> bool:
    try:
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return manifest.get("domain") == DOMAIN and str(manifest.get("documentation", "")).startswith(OURS)


def install(source: Path = SOURCE, config: Path = HA_CONFIG) -> str:
    """Copies the integration into config/custom_components/vedetta. The answer: "installed", "updated", "same", "foreign" (a folder of
    another integration is there: left alone), "no_config" (the configuration of Home Assistant is not mapped) or "no_source"."""
    if not (source / "manifest.json").is_file():
        return "no_source"
    if not config.is_dir():
        return "no_config"
    target = config / "custom_components" / DOMAIN
    if target.exists() and not _is_ours(target):
        return "foreign"
    if target.exists() and tree_digest(target) == tree_digest(source):
        return "same"
    existed = target.exists()
    target.parent.mkdir(parents=True, exist_ok=True)
    fresh = Path(tempfile.mkdtemp(prefix=".vedetta-new-", dir=target.parent))
    try:
        shutil.copytree(source, fresh / DOMAIN, ignore=shutil.ignore_patterns("__pycache__"))
        old = target.parent / (".vedetta-old-" + fresh.name.rsplit("-", 1)[-1])
        if existed:
            os.replace(target, old)
        os.replace(fresh / DOMAIN, target)
        if existed:
            shutil.rmtree(old, ignore_errors=True)
    finally:
        shutil.rmtree(fresh, ignore_errors=True)
    return "updated" if existed else "installed"


def write_link(target: Path, url: str, key: str) -> bool:
    """LINK_FILE in the copied integration (mode 600: it holds the key); True when it changed."""
    body = json.dumps({"url": url, "key": key}, sort_keys=True) + "\n"
    path = target / LINK_FILE
    try:
        if path.read_text(encoding="utf-8") == body:
            return False
    except OSError:
        pass
    fd, tmp = tempfile.mkstemp(prefix=".link-", dir=target)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(body)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    return True


def docker_link(source: Path = SOURCE, config: Path = HA_CONFIG, own: str | None = None, port: str | None = None) -> str:
    """Docker: install() into the mounted configuration, then the link for the integration (address http://<own>:<port>, the key). The
    answer of install(), or "not_writable" when the folder cannot be written by the container."""
    try:
        result = install(source, config)
        if result in ("installed", "updated", "same") and own and port and integration_key.key():
            write_link(config / "custom_components" / DOMAIN, "http://%s:%s" % (own, port), integration_key.key())
    except PermissionError:
        return "not_writable"
    return result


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


async def _run() -> None:
    result = await asyncio.to_thread(install)
    logger.info("Home Assistant integration: %s", result)
    if result in ("installed", "updated"):
        await _ask_restart()
    await _announce_until_taken()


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
    from .. import netutil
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
    """Under the Supervisor: copy, notice, discovery. In Docker, with the configuration of Home Assistant mounted: copy, link, notice. In
    the background (the start of the app does not wait)."""
    global _task
    if _task and not _task.done():
        return
    if runtime.is_docker():
        if HA_CONFIG.is_dir():
            _task = asyncio.create_task(_run_docker())
        return
    _task = asyncio.create_task(_run())


async def stop() -> None:
    if _task:
        _task.cancel()
