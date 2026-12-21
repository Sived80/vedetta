# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A release carries the signed provenance of its images as files (OpenSSF Scorecard, Signed-Releases: the images were signed on the
registry, but the GitHub release had no file, so it counted as unsigned). tools/ci/release_provenance.sh writes one <image>-X.Y.Z.intoto.jsonl
for each image images.yml publishes (the app, the Docker index, and the small app "Vedetta cards" with its own image per architecture), and
only after checking that the attestation comes from this repo and from the release tag.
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

# the images the workflow publishes: per architecture of the matrix the app and the companion "Vedetta cards", and the Docker index
arches = re.findall(r"^\s*- arch: (\S+)$", workflow, re.M)
check(sorted(arches) == ["aarch64", "amd64"], "images.yml builds: %s" % arches)
cards = re.findall(r'cards_name=ghcr\.io/sived80/\$\{\{ matrix\.arch \}\}-(\S+)"', workflow)
check(cards == ["vedetta-cards"], "images.yml names the companion image per architecture: %s" % cards)
names = ["%s-vedetta" % a for a in arches] + ["%s-%s" % (a, c) for a in arches for c in cards] + ["vedetta"]
loop = re.search(r"^for name in (.+); do$", script, re.M)
check(loop is not None and sorted(loop.group(1).split()) == sorted(names), "the script writes the provenance of every image: %s" % names)
check(len(names) == 5 and len(set(names)) == 5, "five images, each once: %s" % names)
check('oci://ghcr.io/sived80/$name:$version' in script and "ghcr.io/sived80/" in workflow, "same registry as images.yml")
check(re.search(r'gh attestation verify "\$ref" -R Sived80/vedetta --source-ref "refs/tags/v\$version"', script) is not None,
      "it checks the attestation (this repo, the release tag) before writing it")
# the companion is built from the same context as the app, with its own Dockerfile, and signed like the others
check(re.search(r"context: vedetta\n\s+file: vedetta_cards/Dockerfile\n", workflow) is not None, "the companion is built from context vedetta with vedetta_cards/Dockerfile")
check(re.search(r"subject-name: \$\{\{ steps\.v\.outputs\.cards_name \}\}\n\s+subject-digest: \$\{\{ steps\.build_cards\.outputs\.digest \}\}", workflow) is not None,
      "the companion image has its own attestation, of its own digest")
check('grep -q "^version: \\"$version\\"$" vedetta_cards/config.yaml' in workflow, "a release tag must agree with the version of the companion too")
check('"$out/$name-$version.intoto.jsonl"' in script, "the files end in .intoto.jsonl")
check(script.index("attestation verify") < script.index("attestation download") if "attestation download" in script else False,
      "verify comes before download")

if failures:
    print("\n%d FAILED" % len(failures))
    sys.exit(1)
print("ALL OK")
