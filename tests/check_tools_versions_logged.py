# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The start writes in the log the versions of the network tools in use (discussion #79: nmap, nmap-scripts and arp-scan are installed when
the container starts, the one part the signed image does not fix). install-tools.sh runs here with invented nmap, arp-scan and apk first in
PATH: with the tools already there (a restart, or an image built FROM ours with them) nothing is installed and one line tells the three
versions; without apk the scripts are only said to be there or not. The app of Home Assistant sources the script from run.sh, a bashio
script that stops at the first failing command (errexit, pipefail, inherit_errexit): a failing `apk list` emptied the whole line there
(#83, «INFO: Network tools:» with nothing after it). Run that way too, the line must still name the tools.
Needs a POSIX sh (skipped without one).    python tools/run_test.py check_tools_versions_logged.py"""
import os
import shutil
import subprocess  # noqa: S404  runs the shell script of the repository with invented programs
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "vedetta" / "install-tools.sh"

failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    failed += 0 if cond else 1


def fake(folder: Path, name: str, body: str) -> None:
    path = folder / name
    path.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8", newline="\n")
    path.chmod(0o755)


def run(folder: Path, strict: bool = False) -> str:
    env = {**os.environ, "PATH": str(folder) + os.pathsep + os.environ.get("PATH", "")}
    if strict:      # as run.sh of the app sources it: bash with errexit, nounset, pipefail and inherit_errexit (bashio)
        cmd = [BASH, "-c", 'set -o errexit -o nounset -o pipefail; shopt -s inherit_errexit; . "$0" echo', str(SCRIPT)]
    else:
        cmd = [SH, str(SCRIPT), "echo"]
    done = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=30)  # noqa: S603
    return done.stdout + done.stderr


SH = shutil.which("sh")
BASH = shutil.which("bash")
if not SH:
    print("SKIP: no POSIX sh here")
    sys.exit(0)

with tempfile.TemporaryDirectory() as tmp:
    bin_dir = Path(tmp)
    calls = bin_dir / "apk-calls"
    fake(bin_dir, "nmap", 'echo "Nmap version 7.99 ( https://nmap.org )"; echo "Platform: x86_64-alpine-linux-musl"')
    fake(bin_dir, "arp-scan", 'echo "arp-scan 1.10.0" >&2; echo "" >&2; echo "Copyright (C) 2005-2024 Roy Hills" >&2')
    fake(bin_dir, "apk", 'echo "$*" >> "%s"\n[ "$1" = list ] && echo "nmap-scripts-7.99-r0 noarch {nmap} (LicenseRef-Nmap-NPSL) [installed]"\nexit 0'
         % calls.as_posix())
    out = run(bin_dir)
    check("Network tools: nmap 7.99, nmap-scripts 7.99-r0, arp-scan 1.10.0" in out, "the start writes the three versions in one line: %r" % out.strip())
    check("Installing" not in out, "with the tools there nothing is installed")
    asked = calls.read_text(encoding="utf-8") if calls.exists() else ""
    check("add" not in asked, "apk is never asked to install: %r" % asked.strip())

    (bin_dir / "apk").unlink()
    out = run(bin_dir)
    line = next((x for x in out.splitlines() if x.startswith("Network tools:")), "")
    check(line.startswith("Network tools: nmap 7.99, nmap-scripts ") and line.endswith(", arp-scan 1.10.0")
          and any(word in line for word in ("present", "missing")), "without apk the scripts are said to be there or not: %r" % line)

    if BASH:
        fake(bin_dir, "apk", 'echo "apk: unknown command list" >&2; exit 1')
        line = next((x for x in run(bin_dir, strict=True).splitlines() if x.startswith("Network tools:")), "")
        check(line.startswith("Network tools: nmap 7.99, nmap-scripts ") and line.endswith(", arp-scan 1.10.0"),
              "run as bashio runs it, a failing apk does not empty the line (#83): %r" % line)
        (bin_dir / "apk").unlink()

    fake(bin_dir, "nmap", "exit 0")
    out = run(bin_dir)
    check("Network tools: nmap ?," in out, "a program that gives no version is written as ?: %r" % out.strip())

if failed:
    print("%d FAILED" % failed)
    sys.exit(1)
print("ALL OK")
