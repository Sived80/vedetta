# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""THIRD_PARTY_NOTICES.md tells the versions of the Python packages the image installs: every package the app asks for (vedetta/requirements.in)
is in its table with the same version, and the table names no package that is no longer pinned there. The list had stayed at the versions of
an old release (fastapi 0.115.0, starlette 0.38.6, python-multipart), and an outside review took those for the versions really shipped.
Only the direct pins can be checked here: the packages they pull in are listed without a version (they follow the pins), and checking them
would need an install, which a test cannot do offline.
A Dependabot pull request that bumps a pin fails this test until THIRD_PARTY_NOTICES.md is changed in the same commit.
    python tools/run_test.py check_third_party_versions.py"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIN = re.compile(r"^\s*([A-Za-z0-9._-]+)(?:\[[^\]]*\])?\s*==\s*([^\s;#]+)")
ROW = re.compile(r"^\|\s*([^|]+?)\s*\|\s*([0-9][^|\s]*)\s*\|\s*[^|]+\|\s*$")

failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    failed += 0 if cond else 1


def norm(name: str) -> str:
    """The package name as pip compares it (PEP 503): case, "-", "_" and "." do not matter."""
    return re.sub(r"[-_.]+", "-", name).lower()


def pins(text: str) -> dict[str, str]:
    """{normalised name: version} of the lines name==version (extras and markers left out)."""
    return {norm(m.group(1)): m.group(2) for m in map(PIN.match, text.splitlines()) if m}


def table(text: str) -> dict[str, str]:
    """{normalised name: version} of the rows of the notices with a version; the first word of the cell is the package name, so
    "uvicorn (with the "standard" extras)" is uvicorn."""
    rows = {}
    for line in text.splitlines():
        m = ROW.match(line)
        if m:
            rows[norm(m.group(1).split()[0])] = m.group(2)
    return rows


# the direct pins: requirements.txt (made from requirements.in) also pins, by hash, every package these pull in
required = pins((ROOT / "vedetta" / "requirements.in").read_text(encoding="utf-8"))
listed = table((ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8"))
check(len(required) >= 5, "the pins of requirements.in are read: %d" % len(required))
for name, version in sorted(required.items()):
    check(listed.get(name) == version, "%s %s is in THIRD_PARTY_NOTICES.md with the same version (there: %s)" % (name, version, listed.get(name)))
extra = sorted(set(listed) - set(required))
check(not extra, "THIRD_PARTY_NOTICES.md gives a version only to the pinned packages (others: %s)" % (", ".join(extra) or "none"))

# The parsing itself, on invented text.
check(pins("fastapi==1.2.3\nuvicorn[standard]==0.1.0  # web\n# x==9\n") == {"fastapi": "1.2.3", "uvicorn": "0.1.0"}, "pins: extras and comments")
check(table('| uvicorn (with the "standard" extras) | 0.1.0 | BSD |\n| Pulled in | License |\n| a, b | MIT |\n') == {"uvicorn": "0.1.0"},
      "table: rows without a version are not packages with a version")

if failed:
    print("%d FAILED" % failed)
    sys.exit(1)
print("ALL OK")
