#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
# Makes vedetta/requirements.txt from vedetta/requirements.in: every package pinned by version and by hash (all the files of that
# version on PyPI, so amd64 and aarch64 both find theirs). It runs inside the published image (Alpine and its Python), so the packages
# chosen are the ones the image needs. Usage, from the root of the repo, with Docker: sh tools/ci/lock_requirements.sh [image]
set -eu
image="${1:-ghcr.io/sived80/vedetta:latest}"
docker run --rm -v "$PWD/vedetta:/work" -w /work --entrypoint sh "$image" -c '
  python3 -m venv /tmp/lock && /tmp/lock/bin/pip install --quiet --no-cache-dir pip-tools &&
  CUSTOM_COMPILE_COMMAND="sh tools/ci/lock_requirements.sh" /tmp/lock/bin/pip-compile --quiet --generate-hashes --allow-unsafe --strip-extras --no-emit-index-url \
    -o requirements.txt requirements.in'
