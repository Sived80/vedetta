# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The published images say what they are: the update tools of Docker users (and the package page of GitHub) show the name, a line of
description and the links to the source and to the Docker guide, read from the OCI labels of the images and the annotations of the
multi-architecture index. Read from .github/workflows/images.yml."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
flow = (ROOT / ".github" / "workflows" / "images.yml").read_text(encoding="utf-8")
DOCS = "https://github.com/Sived80/vedetta/blob/main/docs/DOCKER.md"
failed = 0
for label in ("org.opencontainers.image.title=Vedetta", "org.opencontainers.image.description=", "org.opencontainers.image.url=https://github.com/",
              "org.opencontainers.image.documentation=" + DOCS, "org.opencontainers.image.source=", "org.opencontainers.image.licenses=GPL-3.0-only"):
    if label not in flow:
        failed += 1
        print("FAILED: the images have no label %s" % label)
for annotation in ("index:org.opencontainers.image.description=", "index:org.opencontainers.image.source=", "index:org.opencontainers.image.licenses="):
    if annotation not in flow:
        failed += 1
        print("FAILED: the multi-architecture index has no annotation %s" % annotation)
print("FAILED: %d" % failed if failed else "ALL OK")
sys.exit(1 if failed else 0)
