#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
# Runs the tests of the Home Assistant integration (test_vedetta_integration.py) inside a real Home Assistant, on Linux (WSL is fine).
# Needs a virtual environment with pytest-homeassistant-custom-component and the matching home-assistant-frontend (Python of that
# Home Assistant): VENV=~/ha-test-venv sh tools/ha_integration/run.sh
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
VENV=${VENV:-$HOME/ha-test-venv}
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/custom_components"
cp -r "$REPO/vedetta/integration/vedetta" "$WORK/custom_components/vedetta"
: > "$WORK/custom_components/__init__.py"            # the test harness imports custom_components as a package
cp "$HERE/test_vedetta_integration.py" "$WORK/"
printf '[pytest]\nasyncio_mode = auto\n' > "$WORK/pytest.ini"
# The harness brings a custom_components package of its own (its testing_config), imported first: ours joins its search path.
printf 'import os\nimport custom_components\ncustom_components.__path__.insert(0, os.path.join(os.path.dirname(__file__), "custom_components"))\n' > "$WORK/conftest.py"
cd "$WORK"
"$VENV/bin/python" -m pytest -q -p no:cacheprovider test_vedetta_integration.py "$@"
