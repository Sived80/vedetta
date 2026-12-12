# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A release carries the signed provenance of its images as files (OpenSSF Scorecard, Signed-Releases: the images were signed on the
registry, but the GitHub release had no file, so it counted as unsigned). tools/ci/release_provenance.sh writes one <image>-X.Y.Z.intoto.jsonl
for each image images.yml publishes, and only after checking that the attestation comes from this repo and from the release tag.
    python tools/run_test.py check_release_provenance.py"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "ci" / "release_provenance.sh"
failures = []


def check(cond: bool, msg: str) -> None:
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        failures.append(msg)


check(SCRIPT.is_file(), "tools/ci/release_provenance.sh is there")
script = SCRIPT.read_text(encoding="utf-8") if SCRIPT.is_file() else ""
workflow = (ROOT / ".github" / "workflows" / "images.yml").read_text(encoding="utf-8")

# the images the workflow publishes: one per architecture of the matrix, and the Docker index
arches = re.findall(r"^\s*- arch: (\S+)$", workflow, re.M)
check(sorted(arches) == ["aarch64", "amd64"], "images.yml builds: %s" % arches)
names = ["%s-vedetta" % a for a in arches] + ["vedetta"]
loop = re.search(r"^for name in (.+); do$", script, re.M)
check(loop is not None and sorted(loop.group(1).split()) == sorted(names), "the script writes the provenance of every image: %s" % names)
check('oci://ghcr.io/sived80/$name:$version' in script and "ghcr.io/sived80/" in workflow, "same registry as images.yml")
check(re.search(r'gh attestation verify "\$ref" -R Sived80/vedetta --source-ref "refs/tags/v\$version"', script) is not None,
      "it checks the attestation (this repo, the release tag) before writing it")
check('"$out/$name-$version.intoto.jsonl"' in script, "the files end in .intoto.jsonl")
check(script.index("attestation verify") < script.index("attestation download") if "attestation download" in script else False,
      "verify comes before download")

if failures:
    print("\n%d FAILED" % len(failures))
    sys.exit(1)
print("ALL OK")
