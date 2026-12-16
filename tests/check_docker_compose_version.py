# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The docker-compose.yml that the README and DOCKER.md download from main names the image of the release, and so do the examples of the
Docker guide: a new installation starts from the version that is out, not from an older one (1.2.3 went out with 1.2.1 in the compose file).
Every "ghcr.io/sived80/vedetta:<version>" in docker-compose.yml, README.md and docs/DOCKER.md is compared with vedetta/VERSION."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
version = (ROOT / "vedetta" / "VERSION").read_text(encoding="utf-8").strip()
IMAGE = re.compile(r"ghcr\.io/sived80/vedetta:(\d+\.\d+\.\d+)")
failed = 0

compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
lines = re.findall(r"^\s*image:\s*(\S+)", compose, re.M)
if lines != ["ghcr.io/sived80/vedetta:" + version]:
    failed += 1
    print("FAILED: the image line of docker-compose.yml is %r, the release is %s" % (lines, version))
for name in ("docker-compose.yml", "README.md", "docs/DOCKER.md"):
    old = sorted({v for v in IMAGE.findall((ROOT / name).read_text(encoding="utf-8")) if v != version})
    if old:
        failed += 1
        print("FAILED: %s names the image %s, the release is %s" % (name, ", ".join(old), version))
print("FAILED: %d" % failed if failed else "ALL OK")
sys.exit(1 if failed else 0)
