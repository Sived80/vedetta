# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Every GitHub workflow gives its token only read access at the top, and a job that must write (push an image, sign it) asks for that
itself. A write permission at the top reaches every job of the workflow, also the ones that never need it: a compromised step there could
push to the registry. OpenSSF Scorecard (Token-Permissions) scored 0 because images.yml asked for packages/id-token write at the top.
    python tools/run_test.py check_workflow_permissions.py"""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
failures = []


def check(cond: bool, msg: str) -> None:
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        failures.append(msg)


def top_level_problems(text: str) -> list[str]:
    """What is wrong with the top-level permissions of one workflow: missing, write-all, or any scope set to write."""
    perms = (yaml.safe_load(text) or {}).get("permissions")
    if perms is None:
        return ["no top-level permissions (the token would get the repository default)"]
    if isinstance(perms, str):
        return [] if perms in ("read-all", "{}") else ["top-level permissions: %s" % perms]
    return ["top-level %s: write" % scope for scope, level in sorted((perms or {}).items()) if level == "write"]


workflows = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
check(len(workflows) >= 4, "the workflows are read: %d" % len(workflows))
for wf in workflows:
    found = top_level_problems(wf.read_text(encoding="utf-8"))
    check(not found, "%s: read-only at the top %s" % (wf.name, found or ""))

# The jobs that publish the images still have what they need (or the release would fail only on the tag, too late).
jobs = yaml.safe_load((ROOT / ".github" / "workflows" / "images.yml").read_text(encoding="utf-8"))["jobs"]
for name in ("image", "manifest"):
    perms = jobs[name].get("permissions") or {}
    for scope in ("packages", "id-token", "attestations"):
        check(perms.get(scope) == "write", "images.yml job %s asks for %s: write" % (name, scope))

# The rule itself, on invented workflows.
check(top_level_problems("permissions:\n  contents: read\n") == [], "read at the top is fine")
check(top_level_problems("permissions: read-all\n") == [], "read-all at the top is fine")
check(top_level_problems("permissions:\n  contents: read\n  packages: write\n") == ["top-level packages: write"], "a write at the top is found")
check(top_level_problems("permissions: write-all\n") != [], "write-all at the top is found")
check(top_level_problems("on: push\n") != [], "no permissions at all is found")

if failures:
    print("\n%d FAILED" % len(failures))
    sys.exit(1)
print("ALL OK")
