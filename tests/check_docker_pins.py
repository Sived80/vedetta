# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The image of the add-on is built the same way every time: the base image is named by a version tag AND by its digest (a tag can be moved by whoever publishes it, a digest cannot), never "latest", and every Python
package is pinned with "==" AND by its hashes (vedetta/requirements.txt, made from requirements.in by tools/ci/lock_requirements.sh, also pins
the packages the direct ones pull in), installed with pip --require-hashes: a file changed on the index after the check does not install. Without it two builds of the same version of the app could differ, and a fix for one user could not be rebuilt for another. How to move to a newer base on purpose is written in the Dockerfile."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "vedetta"


def problems(dockerfile: str, requirements: str) -> list[str]:
    found = []
    froms = [ln.split("#")[0].strip() for ln in dockerfile.splitlines() if ln.strip().upper().startswith("FROM ")]
    if not froms:
        found.append("no FROM line")
    for ln in froms:
        image = ln.split()[1]
        tag = image.split("@")[0].partition(":")[2]
        if not tag or tag == "latest":
            found.append("the base image is not pinned by a version tag: " + ln)
        if not re.search(r"@sha256:[0-9a-f]{64}$", image):
            found.append("the base image is not pinned by its digest: " + ln)
    for req in entries(requirements):
        spec, _, rest = req.partition(" ")
        if not re.match(r"^[A-Za-z0-9_.\-]+(\[[^\]]+\])?==[0-9A-Za-z_.\-+!]+$", spec):
            found.append("the package is not pinned with ==: " + req)
        elif not re.search(r"--hash=sha256:[0-9a-f]{64}", rest):
            found.append("the package is not pinned by hash: " + spec)
    pips = [ln for ln in dockerfile.replace("\\\n", " ").splitlines() if "pip install" in ln]
    if not pips or any("--require-hashes" not in ln for ln in pips):
        found.append("pip install without --require-hashes")
    return found


def entries(requirements: str) -> list[str]:
    """One string per requirement: the continuation lines (" \\" at the end) joined, comments left out."""
    text = re.sub(r"\\\s*\n", " ", requirements)
    return [" ".join(ln.split("#")[0].split()) for ln in text.splitlines() if ln.split("#")[0].strip()]


def missing_direct(locked: str, direct: str) -> list[str]:
    """The direct pins (requirements.in) that the locked file does not pin at the same version: the lock was not made again."""
    norm = lambda name: re.sub(r"[-_.]+", "-", re.sub(r"\[.*\]", "", name)).lower()  # noqa: E731
    have = {norm(e.split(" ")[0].split("==")[0]): e.split(" ")[0].split("==")[-1] for e in entries(locked)}
    return [e for e in entries(direct) if have.get(norm(e.split("==")[0])) != e.split("==")[-1]]


DIGEST = "sha256:" + "ab" * 32
HASH = " \\\n    --hash=sha256:" + "cd" * 32 + "\n"
PIP = "RUN pip install --require-hashes -r r.txt\n"
assert problems(PIP + "FROM ghcr.io/x/base:3.24-2026.10.0@%s\n" % DIGEST, "fastapi==0.115.0" + HASH + "    # via x\nuvicorn==0.30.6" + HASH) == []
assert problems("FROM ghcr.io/x/base:latest\n" + PIP, "") and problems("FROM ghcr.io/x/base\n" + PIP, ""), "latest or no tag"
assert problems("FROM ghcr.io/x/base:3.24\n" + PIP, ""), "a tag without digest"
assert problems("FROM ghcr.io/x/base@%s\n" % DIGEST + PIP, ""), "a digest without tag"
assert problems("RUN true\n", ""), "no FROM"
assert problems("FROM ghcr.io/x/base:3.24@%s\n" % DIGEST + PIP, "fastapi>=0.1" + HASH), "unpinned package"
assert problems("FROM ghcr.io/x/base:3.24@%s\n" % DIGEST + PIP, "fastapi==0.1\n") == ["the package is not pinned by hash: fastapi==0.1"]
assert problems("FROM ghcr.io/x/base:3.24@%s\nRUN pip install -r r.txt\n" % DIGEST, "fastapi==0.1" + HASH) == ["pip install without --require-hashes"]
assert missing_direct("fastapi==0.2" + HASH + "pynacl==1.6" + HASH, "fastapi==0.2\nPyNaCl==1.6  # c\n") == []
assert missing_direct("fastapi==0.1" + HASH, "fastapi==0.2\nuvicorn[standard]==1\n") == ["fastapi==0.2", "uvicorn[standard]==1"]

locked = (ROOT / "requirements.txt").read_text(encoding="utf-8")
real = problems((ROOT / "Dockerfile").read_text(encoding="utf-8"), locked)
assert not real, real
stale = missing_direct(locked, (ROOT / "requirements.in").read_text(encoding="utf-8"))
assert not stale, ("requirements.txt was not made again from requirements.in (tools/ci/lock_requirements.sh)", stale)
print("ALL OK")
