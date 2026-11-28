# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The CI checks the packages of the app for known vulnerabilities: the Tests workflow installs pip-audit in a venv of its own (its packages
must not change the versions the tests run with) from tools/ci/requirements-audit.txt, pinned by version and by hash like ruff, and runs it
with --strict on vedetta/requirements.txt. Dependabot looks after that file (directory /tools/ci).
    python tools/run_test.py check_ci_audit.py"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
AUDIT_FILE = ROOT / "tools" / "ci" / "requirements-audit.txt"

failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    failed += 0 if cond else 1


def requirements(text: str) -> list[tuple[str, str, int]]:
    """(name, version, number of hashes) of each requirement of a hashed file (continuation lines joined)."""
    joined = re.sub(r"\\\s*\n", " ", "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#")))
    out = []
    for line in filter(str.strip, joined.splitlines()):
        m = re.match(r"\s*([A-Za-z0-9._-]+)==(\S+)", line)
        out.append((m.group(1).lower(), m.group(2), line.count("--hash=sha256:")) if m else (line.strip(), "", 0))
    return out


check(AUDIT_FILE.is_file(), "tools/ci/requirements-audit.txt is there")
reqs = requirements(AUDIT_FILE.read_text(encoding="utf-8")) if AUDIT_FILE.is_file() else []
check(any(name == "pip-audit" for name, _, _ in reqs), "it pins pip-audit")
check(reqs and all(version and hashes for _, version, hashes in reqs), "every package in it has an exact version and at least one hash: %s"
      % [r for r in reqs if not (r[1] and r[2])])

steps = yaml.safe_load((ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8"))["jobs"]["tests"]["steps"]
runs = [s.get("run") or "" for s in steps]
audit = next((r for r in runs if "pip-audit" in r and "requirements-audit.txt" in r), "")
check(bool(audit), "the Tests job has a pip-audit step")
check("-m venv" in audit and "--require-hashes -r tools/ci/requirements-audit.txt" in audit, "pip-audit goes in a venv of its own, from the hashed file")
check(re.search(r"pip-audit\"?\s+--strict\s+-r vedetta/requirements\.txt", audit) is not None, "it checks vedetta/requirements.txt with --strict")
tests_at = next((i for i, r in enumerate(runs) if "run_tests.py" in r), -1)
check(0 <= runs.index(audit) < tests_at if audit in runs else False, "it runs before the tests")

dependabot = yaml.safe_load((ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8"))["updates"]
check(any(u["package-ecosystem"] == "pip" and u["directory"] == "/tools/ci" for u in dependabot), "Dependabot updates the pins of /tools/ci")

# The reading itself, on invented text.
check(requirements("a==1 \\\n    --hash=sha256:00\n# c==3\nb==2\n") == [("a", "1", 1), ("b", "2", 0)], "requirements: continuations and comments")

if failed:
    print("%d FAILED" % failed)
    sys.exit(1)
print("ALL OK")
