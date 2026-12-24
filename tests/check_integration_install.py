# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The installer of the Home Assistant integration (vedetta/app/ha/integration_install.py), shared by the Docker opt-in and by the app
"Vedetta cards" (vedetta_cards/). Everything runs in temporary folders, with an invented integration or the real one, never a real
configuration:
- install, same, updated: nothing left behind (no staging folder, no backup);
- never over what is not ours: another documentation link, another domain, a manifest or a folder that is a symlink: left alone;
- never through a symlink: custom_components as a link, a link inside the image, a link inside the installed copy (not read, not followed);
- the update is a swap with two renames: when the second one fails the previous version is back and nothing is lost;
- after a crash between the renames the next install puts the backup back; stale backups of ours are removed, others are never touched;
- one install at a time (a held lock answers "busy");
- LINK_FILE (Docker) is written in the new copy, mode 600, and follows a new address when nothing else changed;
- main() (the app): clear messages, exit code 0 when done and 1 when a person has to act;
- the files of the app "Vedetta cards" and the main app without any access to the configuration of Home Assistant.
Invented values only.
    python tools/run_test.py check_integration_install.py"""
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vedetta"))
from app.ha import integration_install as ii  # noqa: E402

failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    failed += 0 if cond else 1


def make_source(base: Path, marker: str = "one") -> Path:
    src = base / "src" / "vedetta"
    (src / "sub").mkdir(parents=True, exist_ok=True)
    (src / "manifest.json").write_text(json.dumps({"domain": "vedetta", "documentation": ii.OURS, "version": "0.0.1"}), encoding="utf-8")
    (src / "const.py").write_text("MARKER = %r\n" % marker, encoding="utf-8")
    (src / "sub" / "x.txt").write_text("x\n", encoding="utf-8")
    return src


def names(cfg: Path) -> list[str]:
    return sorted(p.name for p in (cfg / "custom_components").iterdir() if p.name != ii.LOCK_FILE)


def can_link(base: Path) -> bool:
    try:
        os.symlink(base, base.parent / "probe-link")
        (base.parent / "probe-link").unlink()
        return True
    except (OSError, NotImplementedError):
        return False


real = ROOT / "vedetta" / "integration" / "vedetta"
with tempfile.TemporaryDirectory() as tmp_s:
    tmp = Path(tmp_s)
    links = can_link(tmp)

    # ---- install, same, updated
    cfg = tmp / "a"
    cfg.mkdir()
    src = make_source(tmp / "a")
    dst = cfg / "custom_components" / "vedetta"
    check(ii.install(src, cfg / "missing") == "no_config", "the configuration is not mapped: nothing")
    check(ii.install(cfg / "nowhere", cfg) == "no_source" and not (cfg / "custom_components").exists(), "no integration in the image: nothing, no folder made")
    check(ii.install(src, cfg) == "installed" and ii.tree_digest(dst) == ii.tree_digest(src), "first install: the copy is the image")
    check(ii.install(src, cfg) == "same" and names(cfg) == ["vedetta"], "again: the same, nothing left")
    (dst / "const.py").write_text("# older\n", encoding="utf-8")
    (dst / "__pycache__").mkdir()
    check(ii.install(src, cfg) == "updated" and ii.tree_digest(dst) == ii.tree_digest(src) and not (dst / "__pycache__").exists(), "another version: updated")
    check(names(cfg) == ["vedetta"], "no staging folder and no backup left behind")
    check(ii.install(real, tmp / "real") == "no_config", "the real integration: no configuration, nothing")
    (tmp / "real").mkdir()
    check(ii.install(real, tmp / "real") == "installed", "the integration of the image installs")

    # ---- never over what is not ours
    def foreign_case(label: str, build) -> None:
        c = tmp / ("f-" + re.sub(r"\W+", "", label))
        (c / "custom_components").mkdir(parents=True)
        mine = make_source(c)
        build(c / "custom_components")
        before = sorted(str(p.relative_to(c)) for p in (c / "custom_components").rglob("*"))
        check(ii.install(mine, c) == "foreign", "%s: foreign" % label)
        lock = c / "custom_components" / ii.LOCK_FILE
        after = sorted(str(p.relative_to(c)) for p in (c / "custom_components").rglob("*") if p != lock)
        check(after == before, "%s: only the installer lock may be added" % label)

    def other_manifest(doc: str, domain: str = "vedetta"):
        def build(cc: Path) -> None:
            (cc / "vedetta").mkdir()
            (cc / "vedetta" / "manifest.json").write_text(json.dumps({"domain": domain, "documentation": doc}), encoding="utf-8")
            (cc / "vedetta" / "keep.txt").write_text("mine\n", encoding="utf-8")
        return build

    foreign_case("another documentation link", other_manifest("https://example.invalid/other"))
    foreign_case("a link that only starts like ours", other_manifest(ii.OURS + "-fork"))
    foreign_case("another domain", other_manifest(ii.OURS, "other"))

    def no_manifest(cc: Path) -> None:
        (cc / "vedetta").mkdir()
        (cc / "vedetta" / "notes.txt").write_text("hello\n", encoding="utf-8")

    foreign_case("a folder without manifest", no_manifest)
    if links:
        def link_target(cc: Path) -> None:
            elsewhere = cc.parent / "elsewhere"
            elsewhere.mkdir()
            (elsewhere / "manifest.json").write_text(json.dumps({"domain": "vedetta", "documentation": ii.OURS}), encoding="utf-8")
            os.symlink(elsewhere, cc / "vedetta", target_is_directory=True)

        def link_manifest(cc: Path) -> None:
            (cc / "vedetta").mkdir()
            outside = cc.parent / "manifest-elsewhere.json"
            outside.write_text(json.dumps({"domain": "vedetta", "documentation": ii.OURS}), encoding="utf-8")
            os.symlink(outside, cc / "vedetta" / "manifest.json")

        foreign_case("the folder is a symlink", link_target)
        foreign_case("the manifest is a symlink", link_manifest)
        check((tmp / "f-thefolderisasymlink" / "elsewhere" / "manifest.json").is_file(), "the folder behind the link is untouched")

        # custom_components itself a link: nothing written through it
        c = tmp / "linked"
        (c).mkdir()
        outside = tmp / "outside-custom"
        outside.mkdir()
        os.symlink(outside, c / "custom_components", target_is_directory=True)
        check(ii.install(make_source(c), c) == "unsafe" and not any(outside.iterdir()), "custom_components is a symlink: unsafe, nothing written through it")

        # a link inside the image: refused
        c = tmp / "linksrc"
        c.mkdir()
        s = make_source(c)
        os.symlink(tmp / "a", s / "bad")
        check(ii.install(s, c) == "unsafe" and not (c / "custom_components").exists(), "a link inside the integration of the image: unsafe, nothing written")

        # the digest never reads through a link
        c = tmp / "digest"
        c.mkdir()
        s = make_source(c)
        secret = c / "secret.txt"
        secret.write_text("secret-one\n", encoding="utf-8")
        os.symlink(secret, s / "link.txt")
        d1 = ii.tree_digest(s)
        secret.write_text("secret-two\n", encoding="utf-8")
        check(d1 == ii.tree_digest(s) and ii.has_links(s), "the digest counts a link by its own text, never through it")
        # an installed copy that got a link: it differs from the image, is replaced and the file behind the link stays as it was
        c = tmp / "copylink"
        c.mkdir()
        s = make_source(c)
        ii.install(s, c)
        victim = c / "victim.txt"
        victim.write_text("keep\n", encoding="utf-8")
        os.symlink(victim, c / "custom_components" / "vedetta" / "evil.txt")
        check(ii.install(s, c) == "updated" and not (c / "custom_components" / "vedetta" / "evil.txt").exists() and victim.read_text(encoding="utf-8") == "keep\n",
              "a link added to the installed copy: replaced by the image, the file behind it untouched")
    else:
        print("skip: this system cannot make symlinks (the symlink cases)")

    # ---- the second rename fails: the previous version is back
    c = tmp / "rollback"
    c.mkdir()
    s1 = make_source(c, "old")
    ii.install(s1, c)
    s2 = make_source(c, "new")
    calls = []
    real_rename = ii._rename

    def second_fails(a, b):
        calls.append((Path(a).name, Path(b).name))
        if len(calls) == 2:
            raise OSError("disk says no")
        return real_rename(a, b)

    ii._rename = second_fails
    try:
        result = ii.install(s2, c)
    finally:
        ii._rename = real_rename
    check(result == "failed" and len(calls) == 3, "the second rename fails, the undo is the third: failed (%s, %d renames)" % (result, len(calls)))
    check((c / "custom_components" / "vedetta" / "const.py").read_text(encoding="utf-8") == "MARKER = 'old'\n", "the previous version is back, whole")
    check(names(c) == ["vedetta"], "no staging folder and no backup left")
    check(ii.install(s2, c) == "updated" and (c / "custom_components" / "vedetta" / "const.py").read_text(encoding="utf-8") == "MARKER = 'new'\n", "the next install goes through")

    # ... and when even the undo fails, the backup stays and the next install restores it
    c = tmp / "rollback2"
    c.mkdir()
    ii.install(make_source(c, "old"), c)
    calls.clear()

    def only_first(a, b):
        calls.append(1)
        if len(calls) >= 2:
            raise OSError("disk says no")
        return real_rename(a, b)

    ii._rename = only_first
    try:
        ii.install(make_source(c, "new"), c)
    finally:
        ii._rename = real_rename
    olds = [n for n in names(c) if n.startswith(ii.OLD_PREFIX)]
    check(len(olds) == 1 and "vedetta" not in names(c), "the undo failed too: the old version waits in its backup (%s)" % olds)
    check(ii.install(make_source(c, "new"), c) == "updated" and names(c) == ["vedetta"], "the next install puts it back first, then updates")

    # ---- recovery after a crash between the renames
    c = tmp / "crash"
    c.mkdir()
    s = make_source(c, "new")
    ii.install(s, c)
    cc = c / "custom_components"
    (cc / "vedetta").rename(cc / (ii.OLD_PREFIX + "abcd1234"))
    check(ii.install(s, c) == "same" and names(c) == ["vedetta"], "crash before the second rename: the backup comes back (the same as the image)")
    (tmp / "crash-old").mkdir(exist_ok=True)
    ii.install(make_source(tmp / "crash-old", "older"), c)
    (cc / "vedetta").rename(cc / (ii.OLD_PREFIX + "abcd1234"))
    check(ii.install(s, c) == "updated" and names(c) == ["vedetta"] and (cc / "vedetta" / "const.py").read_text(encoding="utf-8") == "MARKER = 'new'\n",
          "crash, and the version of the backup is older: restored, then updated")
    # a stale backup of ours next to a good copy: removed; a staging folder: removed
    (cc / (ii.OLD_PREFIX + "stale001")).mkdir()
    (cc / (ii.OLD_PREFIX + "stale001") / "manifest.json").write_text(json.dumps({"domain": "vedetta", "documentation": ii.OURS}), encoding="utf-8")
    (cc / (ii.NEW_PREFIX + "left0001") / "vedetta").mkdir(parents=True)
    (cc / (ii.NEW_PREFIX + "left0001") / "vedetta" / "half.py").write_text("x", encoding="utf-8")
    check(ii.install(s, c) == "same" and names(c) == ["vedetta"], "a stale backup of ours and a stale staging folder are removed")
    # what is not ours stays: a backup with another manifest, a folder of someone else with a similar name, a backup next to a foreign folder
    (cc / (ii.OLD_PREFIX + "other001")).mkdir()
    (cc / (ii.OLD_PREFIX + "other001") / "manifest.json").write_text(json.dumps({"domain": "vedetta", "documentation": "https://example.invalid/x"}), encoding="utf-8")
    (cc / ".vedetta-old-").mkdir()
    (cc / ".vedetta-old-weird.bak").mkdir()
    (cc / ".vedetta-new-mine").mkdir()
    (cc / ".vedetta-new-mine" / "mine.txt").write_text("user file\n", encoding="utf-8")
    (cc / "vedetta.bak").mkdir()
    check(ii.install(s, c) == "same", "the same again")
    left = sorted(p.name for p in cc.iterdir() if p.name != ii.LOCK_FILE)
    check(left == [".vedetta-new-mine", ".vedetta-old-", ".vedetta-old-other001", ".vedetta-old-weird.bak", "vedetta", "vedetta.bak"],
          "a backup that is not ours and every look-alike folder: never removed (%s)" % left)
    check((cc / ".vedetta-new-mine" / "mine.txt").is_file(), "a staging-looking folder that holds a file of someone else: kept")
    # foreign vedetta + backup of ours: nothing restored, nothing deleted
    shutil_target = cc / "vedetta"
    for child in list(shutil_target.iterdir()):
        child.unlink() if child.is_file() else None
    (shutil_target / "manifest.json").write_text(json.dumps({"domain": "vedetta", "documentation": "https://example.invalid/mine"}), encoding="utf-8")
    (cc / (ii.OLD_PREFIX + "ours0001")).mkdir()
    (cc / (ii.OLD_PREFIX + "ours0001") / "manifest.json").write_text(json.dumps({"domain": "vedetta", "documentation": ii.OURS}), encoding="utf-8")
    check(ii.install(s, c) == "foreign" and (cc / (ii.OLD_PREFIX + "ours0001")).is_dir() and "example.invalid/mine" in (shutil_target / "manifest.json").read_text(encoding="utf-8"),
          "a foreign vedetta folder: left alone, and the backup of ours is neither restored over it nor removed")

    # ---- one install at a time
    c = tmp / "locked"
    c.mkdir()
    s = make_source(c)
    if ii.fcntl is not None:
        (c / "custom_components").mkdir()
        fd = os.open(c / "custom_components" / ii.LOCK_FILE, os.O_RDWR | os.O_CREAT, 0o600)
        ii.fcntl.flock(fd, ii.fcntl.LOCK_EX)
        try:
            check(ii.install(s, c, lock_timeout=0.2) == "busy" and names(c) == [], "another process holds the lock: busy, nothing written")
        finally:
            os.close(fd)
        check(ii.install(s, c, lock_timeout=0.2) == "installed", "the lock released: installed")
        # two processes at once: one install, one same, never a broken folder
        c2 = tmp / "race"
        c2.mkdir()
        s2 = make_source(c2)
        code = "import sys; sys.path.insert(0, %r); from app.ha import integration_install as ii; from pathlib import Path; print(ii.install(Path(%r), Path(%r)))" % (
            str(ROOT / "vedetta"), str(s2), str(c2))
        procs = [subprocess.Popen([sys.executable, "-B", "-c", code], stdout=subprocess.PIPE, text=True) for _ in range(4)]  # noqa: S603 (fixed arguments)
        results = sorted(p.communicate()[0].strip() for p in procs)
        check(results == ["installed", "same", "same", "same"] and ii.tree_digest(c2 / "custom_components" / "vedetta") == ii.tree_digest(s2),
              "four installs at once: one installs, the others find it done (%s)" % results)
    else:
        print("skip: no flock on this system (the lock between processes)")
    ii._thread_lock.acquire()
    try:
        check(ii.install(s, tmp / "locked", lock_timeout=0.1) == "busy", "the lock of the threads of the process held: busy")
    finally:
        ii._thread_lock.release()

    # ---- LINK_FILE (Docker)
    c = tmp / "link"
    c.mkdir()
    s = make_source(c)
    link = {"url": "http://192.0.2.5:8765", "key": "k" * 30}
    target = c / "custom_components" / "vedetta"
    check(ii.install(s, c, link=link) == "installed" and json.loads((target / ii.LINK_FILE).read_text(encoding="utf-8")) == link, "the link is in the new copy")
    if os.name == "posix":
        check(stat.S_IMODE((target / ii.LINK_FILE).stat().st_mode) == 0o600, "link.json readable by the owner only (600)")
    check(ii.tree_digest(target) == ii.tree_digest(s), "link.json is not part of the integration")
    check(ii.install(s, c, link=link) == "same", "the same link: same")
    check(ii.install(s, c, link={"url": "http://192.0.2.6:8765", "key": "k" * 30}) == "same"
          and json.loads((target / ii.LINK_FILE).read_text(encoding="utf-8"))["url"] == "http://192.0.2.6:8765", "a new address: only link.json changes")
    make_source(c, "newer")
    check(ii.install(s, c, link=link) == "updated" and json.loads((target / ii.LINK_FILE).read_text(encoding="utf-8")) == link, "an update brings the link along")
    check(sorted(p.name for p in target.iterdir() if p.name.startswith(".link-")) == [], "no temporary file of the link left")

    # ---- main(): the app Vedetta cards
    def run_main(cfg_dir: Path, source: Path | None = None) -> tuple[int, str]:
        env = dict(os.environ, VEDETTA_HA_CONFIG_DIR=str(cfg_dir))
        script = ROOT / "vedetta" / "app" / "ha" / "integration_install.py"
        if source is not None:        # a copy of the module in an invented image: SOURCE is found from the place of the file
            image = tmp / "image" / "app" / "ha"
            image.mkdir(parents=True, exist_ok=True)
            (image / script.name).write_bytes(script.read_bytes())
            shutil_copy(source, tmp / "image" / "integration" / "vedetta")
            script = image / script.name
        r = subprocess.run([sys.executable, "-I", "-B", str(script)], env=env, capture_output=True, text=True, timeout=60, check=False)  # noqa: S603 (fixed arguments)
        return r.returncode, r.stdout + r.stderr

    def shutil_copy(a: Path, b: Path) -> None:
        import shutil
        if b.exists():
            shutil.rmtree(b)
        shutil.copytree(a, b)

    c = tmp / "cli"
    c.mkdir()
    code, out = run_main(c)
    check(code == 0 and "installed" in out and "Restart Home Assistant" in out and (c / "custom_components" / "vedetta" / "manifest.json").is_file(),
          "the app: installs the integration of the image, says to restart Home Assistant, exit 0 (%r)" % out[:90])
    code, out = run_main(c)
    check(code == 0 and "nothing to do" in out, "the app, again: already up to date, exit 0")
    (c / "custom_components" / "vedetta" / "const.py").write_text("# changed\n", encoding="utf-8")
    code, out = run_main(c)
    check(code == 0 and "updated" in out and "Restart Home Assistant" in out, "the app, the copy differs: updated, exit 0")
    code, out = run_main(tmp / "no-such-config")
    check(code == 1 and "not mapped" in out, "the app, no configuration mapped: a clear message, exit 1")
    (c / "custom_components" / "vedetta" / "manifest.json").write_text(json.dumps({"domain": "vedetta", "documentation": "https://example.invalid/o"}), encoding="utf-8")
    code, out = run_main(c)
    check(code == 1 and "not the Vedetta integration" in out and "example.invalid" in (c / "custom_components" / "vedetta" / "manifest.json").read_text(encoding="utf-8"),
          "the app, a folder of someone else: a clear message, exit 1, folder untouched")
    if links:
        c = tmp / "cli-link"
        c.mkdir()
        os.symlink(tmp / "outside-custom", c / "custom_components", target_is_directory=True)
        code, out = run_main(c)
        check(code == 1 and "link" in out, "the app, custom_components is a link: refused, exit 1")

# ---- the files of the app and of the main app
cards = ROOT / "vedetta_cards"
cfgtxt = (cards / "config.yaml").read_text(encoding="utf-8")
top = {m.group(1): m.group(2).strip() for m in re.finditer(r"^([a-z_]+):[ \t]*(.*)$", cfgtxt, re.M)}
check(top.get("slug") == "vedetta_cards" and top.get("name") == "Vedetta cards", "Vedetta cards: its own slug and name")
check(top.get("version", "").strip('"') == (ROOT / "vedetta" / "VERSION").read_text(encoding="utf-8").strip(), "Vedetta cards: the version of the app (one integration, one version)")
check(top.get("startup") == "once" and top.get("boot") == "manual", "Vedetta cards: runs once, started by hand")
check(top.get("image", "").endswith("{arch}-vedetta-cards") and top.get("image") != "ghcr.io/sived80/{arch}-vedetta", "Vedetta cards: its own image")
maps = re.findall(r"^\s+- type: (\S+)\n\s+read_only: (\S+)", cfgtxt, re.M)
check(maps == [("homeassistant_config", "false")] and len(re.findall(r"^map:", cfgtxt, re.M)) == 1, "Vedetta cards: the only folder is the Home Assistant configuration, writable (%s)" % maps)
for key in ("host_network", "privileged", "full_access", "homeassistant_api", "hassio_api", "auth_api", "hassio_role", "ingress", "ingress_port", "panel_icon", "ports", "services",
            "discovery", "devices", "udev", "uart", "usb", "video", "audio", "gpio", "kernel_modules", "docker_api", "host_pid", "host_ipc", "host_dbus", "apparmor", "watchdog", "backup"):
    check(top.get(key) is None, "Vedetta cards: no '%s'" % key)
check("SUPERVISOR_TOKEN" not in cfgtxt and "token:" not in cfgtxt, "Vedetta cards: no token is asked for")

apparmor = (cards / "apparmor.txt").read_text(encoding="utf-8")
rules = [ln.strip() for ln in apparmor.splitlines() if ln.strip() and not ln.strip().startswith("#")]
check(len(re.findall(r"^profile (\S+)", apparmor, re.M)) == 1 and re.search(r"^profile vedetta_cards flags=\(attach_disconnected,mediate_deleted\) \{", apparmor, re.M) is not None,
      "AppArmor: one profile, named after the slug")
check(not [r for r in rules if r.startswith("network") and not r.startswith(("network unix"))], "AppArmor: no network rule but unix sockets")
check({"deny network inet,", "deny network inet6,", "deny network packet,", "deny network netlink,"} <= set(rules), "AppArmor: the network sockets are denied by name")
check("file," not in rules and not [r for r in rules if re.match(r"^(mount|umount|remount|pivot_root|ptrace|change_profile|dbus|capability (net_|sys_admin|sys_ptrace|sys_module|sys_rawio|dac_read_search))", r)],
      "AppArmor: no blanket file rule, no mount, ptrace, change of profile, no network or admin capability")
check("capability net_raw," not in rules and "capability net_bind_service," not in rules, "AppArmor: no NET_RAW and no NET_BIND_SERVICE")
writes = [r.split()[0] for r in rules if re.match(r"^\S+ [a-z]*w[a-z]*,$", r) and r.split()[0].startswith("/")]
check(sorted(writes) == ["/dev/**", "/homeassistant/custom_components/", "/homeassistant/custom_components/**", "/run/**", "/tmp/**"],  # noqa: S108 (a rule of the profile, not a place we use)
      "AppArmor: it can write only custom_components and the runtime places (%s)" % writes)
check(not [r for r in rules if r.startswith("/homeassistant") and r.split()[0] not in ("/homeassistant/", "/homeassistant/custom_components/", "/homeassistant/custom_components/**")],
      "AppArmor: nothing else of /homeassistant")


def _glob_re(path):
    """An AppArmor path glob as a regular expression: ** any path, * one name, {a,b} either."""
    out, i = "", 0
    while i < len(path):
        if path.startswith("**", i):
            out, i = out + ".*", i + 2
        elif path[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif path[i] == "{":
            end = path.index("}", i)
            out, i = out + "(?:" + "|".join(re.escape(p) for p in path[i + 1:end].split(",")) + ")", end + 1
        else:
            out, i = out + re.escape(path[i]), i + 1
    return re.compile(out + r"\Z")


def _allows(path, perm):
    return any(_glob_re(r.split()[0]).match(path) and perm in r.split()[1].rstrip(",") for r in rules
               if r.startswith("/") and len(r.split()) == 2)


# s6-overlay (the entry point of the base image) copies itself to /run at start and runs from there: without the right to run
# /run/s6/basedir/bin/init the app stops with "Permission denied" before the installer (issue #145, Home Assistant OS).
for exe in ("/init", "/package/admin/s6-overlay-3.2.3.2/libexec/stage0", "/run/s6/basedir/bin/init", "/run/service/s6-linux-init-shutdownd/run",
            "/command/s6-svscan", "/usr/bin/python3"):  # noqa: S108
    check(_allows(exe, "x"), "AppArmor: the start chain can run %s" % exe)
check(any(r.split()[0] == "/run/" and "r" in r.split()[1] for r in rules if len(r.split()) == 2), "AppArmor: s6-rc-init can list /run itself")
check(not _allows("/homeassistant/custom_components/vedetta/x", "x") and not _allows("/tmp/x", "x"), "AppArmor: nothing written by the app can be run")  # noqa: S108

docker = (cards / "Dockerfile").read_text(encoding="utf-8")
check(re.search(r"^FROM ghcr\.io/home-assistant/base:\S+@sha256:[0-9a-f]{64}$", docker, re.M) is not None
      and re.search(r"^FROM (\S+)$", docker, re.M).group(1) == re.search(r"^FROM (\S+)$", (ROOT / "vedetta" / "Dockerfile").read_text(encoding="utf-8"), re.M).group(1),
      "Dockerfile: the same pinned base as the app (tag and digest)")
check("COPY app/ha/integration_install.py /app/app/ha/integration_install.py" in docker and "COPY integration/vedetta /app/integration/vedetta" in docker,
      "Dockerfile: the installer and the single source of the integration, from the context vedetta/")
check(not re.search(r"pip|venv|requirements", docker.split("CMD")[0].replace("no pip, no venv", "")), "Dockerfile: no dependency to install (stdlib only)")
check('CMD ["python3", "-I", "/app/app/ha/integration_install.py"]' in docker and "EXPOSE" not in docker, "Dockerfile: runs the installer once, opens no port")
check(not (cards / "integration").exists(), "the integration has one source only (vedetta/integration/vedetta)")

main_cfg = (ROOT / "vedetta" / "config.yaml").read_text(encoding="utf-8")
check("homeassistant_config" not in re.sub(r"(?m)^#.*$", "", main_cfg) and "map:" not in main_cfg, "the main app: no access to the configuration of Home Assistant")
check("discovery:\n  - vedetta" in main_cfg, "the main app: still announces itself (discovery)")
check("COPY integration /app/integration" in (ROOT / "vedetta" / "Dockerfile").read_text(encoding="utf-8"), "the main image: still carries the integration (Docker opt-in)")
source_text = (ROOT / "vedetta" / "app" / "ha" / "integration_install.py").read_text(encoding="utf-8")
stdlib = set(sys.stdlib_module_names)
imported = {m.group(1) for m in re.finditer(r"^(?:from|import) ([A-Za-z_]+)", source_text, re.M)} | {m.group(1) for m in re.finditer(r"^    import ([A-Za-z_]+)", source_text, re.M)}
check(imported <= stdlib and not re.search(r"^from \.", source_text, re.M), "the installer imports the standard library only (%s)" % sorted(imported - stdlib))

print("ALL OK" if not failed else "FAILED: %d" % failed)
sys.exit(1 if failed else 0)
