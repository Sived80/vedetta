# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Puts the Home Assistant integration "Vedetta" (the two dashboard cards) into custom_components/vedetta of the Home Assistant configuration.

Used by two callers, so it imports nothing but the standard library (and no sibling module: it also runs as a script):
- ha/integration_link.py: Docker, with the configuration mounted at /homeassistant (opt-in);
- the app "Vedetta cards" (vedetta_cards/): started by hand under the Supervisor, it runs main() once and exits. It is the only app that maps
  the configuration of Home Assistant, so the main app has no write access to it.

What install() guarantees, whatever happened before (a crash, a second process, a full disk):
- it writes only inside <config>/custom_components, and never follows a symlink: custom_components itself, the folder vedetta or its
  manifest.json being a link means "not ours, left alone"; the integration of the image must hold no link either;
- it never replaces a folder that is not ours: ours = manifest.json with domain "vedetta" and exactly our documentation link;
- one install at a time (a lock file next to the folder, plus a lock for the threads of one process), so two starts never swap together;
- the new copy is made in a hidden folder next to the old one, checked against the image, and swapped in by two renames (old -> backup,
  new -> vedetta): Home Assistant never reads half a copy. When the second rename fails, the first one is undone;
- if the process dies between the two renames, the next install puts the backup back before anything else. Only a hidden folder of ours
  (name .vedetta-old-<id> or .vedetta-new-<id>, manifest.json of ours) is ever restored or removed: other folders and backups stay.
Nothing here commands a device: it only copies the files of the integration."""
import errno
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

try:
    import fcntl                    # POSIX only: without it (Windows, tests there) the lock is the one between threads
except ImportError:                 # pragma: no cover
    fcntl = None

DOMAIN = "vedetta"
SOURCE = Path(__file__).resolve().parent.parent.parent / "integration" / DOMAIN        # /app/integration/vedetta in both images
HA_CONFIG = Path(os.environ.get("VEDETTA_HA_CONFIG_DIR", "/homeassistant"))
OURS = "https://github.com/Sived80/vedetta"            # the documentation link of our manifest, compared for equality: another one is someone else's
LINK_FILE = "link.json"                                 # Docker: the address of Vedetta and the key, for the integration (not part of the copy)
LOCK_FILE = ".vedetta-install.lock"
NEW_PREFIX, OLD_PREFIX = ".vedetta-new-", ".vedetta-old-"
BACKUP_NAME = re.compile(r"\.vedetta-old-[A-Za-z0-9_]+")
LOCK_TIMEOUT_S = 30
MANIFEST_MAX = 65536
_thread_lock = threading.Lock()
_rename = os.rename                 # one name for both swaps, so a test can make the second one fail


def _lstat_kind(path: Path):
    """stat.S_IFMT of the path itself (a link is a link, never what it points to), or None when it is not there."""
    try:
        return stat.S_IFMT(os.lstat(path).st_mode)
    except OSError:
        return None


def _is_real_dir(path: Path) -> bool:
    return _lstat_kind(path) == stat.S_IFDIR


def _entry(folder: Path, here: str, name: str):
    """(relative name, path, link target or None) of one thing in the folder; None for LINK_FILE, which is not part of the copy."""
    path = Path(here) / name
    rel = path.relative_to(folder).as_posix()
    if rel == LINK_FILE:
        return None
    return rel, path, os.readlink(path) if path.is_symlink() else None


def _entries(folder: Path):
    """(relative name, path, link target or None) of everything in the folder, sorted; links are listed, never entered; caches are left out."""
    out = []
    for here, dirs, files in os.walk(folder, followlinks=False):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        out += [e for e in (_entry(folder, here, name) for name in dirs + files) if e is not None]
    return sorted(out, key=lambda e: e[0])


def has_links(folder: Path) -> bool:
    return any(link is not None for _, _, link in _entries(folder))


def tree_digest(folder: Path) -> str:
    """One fingerprint of every file of a folder (names and bytes; caches and LINK_FILE left out; a symlink counts by its own text, never
    through it): equal fingerprints = the same integration."""
    h = hashlib.sha256()
    for rel, path, link in _entries(folder):
        if link is not None:
            h.update(b"L:" + rel.encode() + b"\0" + link.encode() + b"\0")
        elif path.is_file():
            h.update(b"F:" + rel.encode() + b"\0" + path.read_bytes() + b"\0")
    return h.hexdigest()


def _is_ours(folder: Path) -> bool:
    """A real folder (not a link) whose manifest.json is a real file with our domain and exactly our documentation link."""
    if not _is_real_dir(folder) or _lstat_kind(folder / "manifest.json") != stat.S_IFREG:
        return False
    try:
        fd = os.open(folder / "manifest.json", os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError:
        return False
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return False
        with os.fdopen(fd, "rb", closefd=False) as f:
            manifest = json.loads(f.read(MANIFEST_MAX).decode("utf-8"))
    except (OSError, ValueError):
        return False
    finally:
        os.close(fd)
    return isinstance(manifest, dict) and manifest.get("domain") == DOMAIN and manifest.get("documentation") == OURS


def _remove_child(full: Path) -> bool:
    """Deletes one thing of a backup; False when a file could not be deleted (the rest is left for the next install)."""
    if _is_real_dir(full):
        shutil.rmtree(full, ignore_errors=True)
        return True
    try:
        os.unlink(full)
    except OSError:
        return False
    return True


def _remove_backup(path: Path) -> None:
    """Deletes a backup of ours, manifest.json last: an interrupted deletion still looks like ours and is finished at the next install."""
    for child in sorted(os.listdir(path), key=lambda n: n == "manifest.json"):
        if not _remove_child(path / child):
            return
    try:
        os.rmdir(path)
    except OSError:
        pass


def _try_flock(fd: int) -> bool:
    """One non-blocking attempt at the exclusive lock: True when taken, False when someone else holds it; any other error is raised."""
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        if exc.errno not in (errno.EAGAIN, errno.EACCES, errno.EWOULDBLOCK):
            raise
        return False
    return True


def _flock_until(fd: int, deadline: float) -> bool:
    """Waits for the exclusive lock until the deadline (time.monotonic); False when it stayed busy."""
    while not _try_flock(fd):
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.05)
    return True


@contextmanager
def _locked(custom: Path, timeout: float):
    """True while this process alone installs (the thread lock, then the lock file when the system has flock); False when it stayed busy."""
    if not _thread_lock.acquire(timeout=max(timeout, 0)):
        yield False
        return
    fd = None
    try:
        if fcntl is not None:
            fd = os.open(custom / LOCK_FILE, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
        yield fd is None or _flock_until(fd, time.monotonic() + timeout)
    finally:
        if fd is not None:
            os.close(fd)                # closing releases the flock; the file stays (removing it would let two installers hold "the" lock)
        _thread_lock.release()


def _recover_entry(custom: Path, name: str) -> None:
    """One name of custom_components after an interrupted install (see _recover)."""
    target = custom / DOMAIN
    entry = custom / name
    if name.startswith(NEW_PREFIX):
        if _is_real_dir(entry) and set(os.listdir(entry)) <= {DOMAIN}:
            shutil.rmtree(entry, ignore_errors=True)
    elif BACKUP_NAME.fullmatch(name) and _is_ours(entry):
        if _lstat_kind(target) is None:
            _rename(entry, target)
        elif _is_ours(target):
            _remove_backup(entry)


def _recover(custom: Path) -> None:
    """After an interrupted install: puts our backup back when vedetta is missing, drops a stale backup of ours when vedetta is there, and
    removes the staging folders left by a crash. Every other name, and every backup that is not ours, is left alone."""
    for name in sorted(os.listdir(custom)):
        _recover_entry(custom, name)


def _link_is_current(path: Path, body: str) -> bool:
    """True when LINK_FILE is a real file that already holds exactly `body`."""
    if _lstat_kind(path) != stat.S_IFREG:
        return False
    try:
        return path.read_text(encoding="utf-8") == body
    except (OSError, ValueError):
        return False


def _write_link(target: Path, link: dict) -> bool:
    """LINK_FILE in the copy (mode 600: it holds the key), replaced atomically; True when it changed."""
    body = json.dumps({"url": link["url"], "key": link["key"]}, sort_keys=True) + "\n"
    path = target / LINK_FILE
    if _link_is_current(path, body):
        return False
    fd, tmp = tempfile.mkstemp(prefix=".link-", dir=target)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(body)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        if os.path.lexists(tmp):
            os.unlink(tmp)
        raise
    return True


def _stage(source: Path, fresh: Path, link: dict | None) -> bool:
    """Makes the new copy in fresh/vedetta (with LINK_FILE when `link`); False when the image changed while it was copied, or it holds a link."""
    shutil.copytree(source, fresh / DOMAIN, symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
    if has_links(fresh / DOMAIN) or tree_digest(fresh / DOMAIN) != tree_digest(source):
        return False
    if link:
        _write_link(fresh / DOMAIN, link)
    return True


def _put_back(old: Path, target: Path) -> None:
    """The second rename failed: the version that was there comes back."""
    if _lstat_kind(target) is None:
        try:
            _rename(old, target)
        except OSError:
            pass                                     # it stays as .vedetta-old-<id>: the next install puts it back


def _swap(source: Path, custom: Path, target: Path, link: dict | None, existed: bool) -> str:
    fresh = Path(tempfile.mkdtemp(prefix=NEW_PREFIX, dir=custom))
    old = custom / (OLD_PREFIX + fresh.name[len(NEW_PREFIX):])
    moved = False
    try:
        if not _stage(source, fresh, link):
            return "failed"
        if existed:
            _rename(target, old)
            moved = True
        _rename(fresh / DOMAIN, target)
    except OSError as exc:
        if moved:
            _put_back(old, target)
        if isinstance(exc, PermissionError):
            raise
        return "failed"
    finally:
        shutil.rmtree(fresh, ignore_errors=True)
    if moved and _is_real_dir(old):
        _remove_backup(old)
    return "updated" if existed else "installed"


def _install_locked(source: Path, custom: Path, link: dict | None) -> str:
    """The install itself, with the lock held."""
    target = custom / DOMAIN
    _recover(custom)
    existed = _lstat_kind(target) is not None
    if existed and not _is_ours(target):
        return "foreign"
    if existed and tree_digest(target) == tree_digest(source):
        if link:
            _write_link(target, link)
        return "same"
    return _swap(source, custom, target, link, existed)


def install(source: Path = SOURCE, config: Path = HA_CONFIG, link: dict | None = None, lock_timeout: float = LOCK_TIMEOUT_S) -> str:
    """Copies the integration into config/custom_components/vedetta (with `link` = {"url", "key"}: LINK_FILE next to it, Docker). The answer:
    "installed", "updated", "same", "foreign" (something that is not ours is there: left alone), "unsafe" (custom_components or the source is a
    link, or not a folder), "busy" (another install holds the lock), "failed" (the swap did not work: the previous version is back),
    "no_config" (the configuration of Home Assistant is not mapped) or "no_source". A PermissionError is not caught: the caller says why."""
    if not (source / "manifest.json").is_file():
        return "no_source"
    if has_links(source):
        return "unsafe"
    if not config.is_dir():
        return "no_config"
    custom = config / "custom_components"
    if _lstat_kind(custom) not in (None, stat.S_IFDIR):
        return "unsafe"
    custom.mkdir(exist_ok=True)
    with _locked(custom, lock_timeout) as got:
        return _install_locked(source, custom, link) if got else "busy"


MESSAGES = {
    "installed": ("The integration was installed in {path}. Restart Home Assistant to load it; then start the Vedetta app: it announces itself and "
                  "Home Assistant offers it under Settings > Devices & services.", 0),
    "updated": ("The integration in {path} was updated. Restart Home Assistant to load the new version.", 0),
    "same": ("The integration in {path} is already up to date: nothing to do.", 0),
    "foreign": ("{path} holds something that is not the Vedetta integration: left untouched. Rename or remove it by hand, then start this app again.", 1),
    "unsafe": ("custom_components (or the integration shipped in this app) is a link or not a folder: refused, nothing written.", 1),
    "busy": ("Another installation is running: nothing written. Start this app again in a minute.", 1),
    "failed": ("The copy did not work. The version that was there before (if any) is still in place; the log of Home Assistant may say more.", 1),
    "no_config": ("The configuration of Home Assistant is not mapped at {config}: nothing written.", 1),
    "no_source": ("The integration is missing from this app: nothing written. Update the app.", 1),
}


def main() -> int:
    """The app "Vedetta cards": install once, say clearly what happened, exit (0 = done or already done, 1 = needs a person)."""
    config = Path(os.environ.get("VEDETTA_HA_CONFIG_DIR", "/homeassistant"))
    path = config / "custom_components" / DOMAIN
    try:
        result = install(SOURCE, config)
    except OSError as exc:
        print("Vedetta cards: could not write %s (%s: %s). Nothing was changed." % (path, type(exc).__name__, exc), flush=True)
        return 1
    text, code = MESSAGES[result]
    print("Vedetta cards: " + text.format(path=path, config=config), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
