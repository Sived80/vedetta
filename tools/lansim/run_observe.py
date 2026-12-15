# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Runs an observation of the virtual LAN (O1: a card removed and its device back; O2: a phone that comes and goes; O3: a device heard by DHCP and Bonjour that answers no ARP; O4: a laptop in Wi-Fi power saving; O5: three devices behind a repeater that lends them its MAC) on one version of the code, or on two, and prints what Vedetta believes about every device after each step and,
with two versions, what differs between them at each step. A change is judged by these tables, not by reading its code. Linux and root only, about ten minutes a version (O2: about forty):

    python3 tools/lansim/run_observe.py --code-dir <a folder holding app/> [--other-code-dir <another>] [--out steps.json]

The two versions run one after the other, never together (one virtual LAN at a time).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from tools.lansim import observe  # noqa: E402
from tools.lansim.scenarios import SCENARIOS  # noqa: E402

OBSERVATIONS = ("O1", "O2", "O3", "O4", "O5")


def report(name: str, result: dict) -> str:
    """The tables of one run, and what changed from each step to the next."""
    out, before = [], {}
    for label, rows in result["steps"]:
        out += ["", "--- %s · %s" % (name, label), observe.render(rows, result["labels"])]
        moved = observe.changes(before, rows, result["labels"]) if before else []
        out += ["  changed since the step before: " + line for line in moved]
        before = rows
    return "\n".join(out)


def compare(a: dict, b: dict) -> str:
    """At each step, what the second version shows differently from the first."""
    out = []
    for (label, rows_a), (_, rows_b) in zip(a["steps"], b["steps"]):
        lines = observe.changes(rows_a, rows_b, a["labels"])
        out += ["", "=== %s: %s" % (label, "the same" if not lines else "%d differences" % len(lines))] + ["  " + line for line in lines]
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--code-dir", required=True)
    parser.add_argument("--other-code-dir")
    parser.add_argument("--observation", default="O1", choices=OBSERVATIONS)
    parser.add_argument("--out", help="the steps of every run as JSON")
    args = parser.parse_args()
    dirs = [os.path.abspath(d) for d in (args.code_dir, args.other_code_dir) if d]
    results = []
    for n, code_dir in enumerate(dirs):
        result = SCENARIOS[args.observation](code_dir)
        results.append(result)
        print(report("ab"[n] + " " + code_dir, result), flush=True)
    if len(results) == 2:
        print("\n######## b compared with a" + compare(*results), flush=True)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump([{"code_dir": d, **r} for d, r in zip(dirs, results)], f, indent=1, sort_keys=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
