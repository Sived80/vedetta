#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
# The signed provenance of the five images of a release (amd64, aarch64, the Docker index, and the two of the app "Vedetta cards"), checked and written as
# <image>-X.Y.Z.intoto.jsonl, to attach to the GitHub release: anyone can then check the images without asking the registry, and
# OpenSSF Scorecard (Signed-Releases) sees that the release is signed. The images and their attestations are made by images.yml.
# Usage, from the root of the repo, after the Images workflow of the tag is green: sh tools/ci/release_provenance.sh X.Y.Z [out dir]
set -eu
version="$1"
out="${2:-dist/provenance-$version}"
mkdir -p "$out"
for name in amd64-vedetta aarch64-vedetta vedetta amd64-vedetta-cards aarch64-vedetta-cards; do
  ref="oci://ghcr.io/sived80/$name:$version"
  # only an attestation made by this repo's workflow for the release tag is written
  gh attestation verify "$ref" -R Sived80/vedetta --source-ref "refs/tags/v$version" > /dev/null
  tmp="$out/.$name"
  rm -rf "$tmp" && mkdir -p "$tmp"
  (cd "$tmp" && gh attestation download "$ref" -R Sived80/vedetta > /dev/null)
  set -- "$tmp"/*.jsonl
  [ "$#" -eq 1 ] && [ -s "$1" ] || { echo "no single attestation file for $name" >&2; exit 1; }
  mv "$1" "$out/$name-$version.intoto.jsonl"
  rmdir "$tmp"
done
ls "$out"
