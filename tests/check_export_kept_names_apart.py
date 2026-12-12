# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The names the export learns from the stores of 1.0 (networks, devices behind the router, former names, history) are names of DIFFERENT
devices: each one gets its own placeholder. Seen on a real export: every name behind the router that was not already known took the label
of the first one, so a thermostat and the router both read "Router-1" (and a network read like a device). Made-up names only.
    python tests/check_export_kept_names_apart.py"""
import os
import sys
import tempfile

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.export import anonymize, export_names, export_zip  # noqa: E402
from app.storage import history as history_mod, network_store  # noqa: E402


class FakeHistory:
    def routed_rows(self):
        return [{"host": "quorvax-gate"}, {"host": "zellit-heater"}, {"host": "brimlo-plug-77"}]


history_mod.history = FakeHistory()
network_store.main_name = lambda: "Plumwood"
network_store.rows = lambda: [{"name": "Garden Things"}, {"name": "Cameras Barn"}]
export_zip._former_names = lambda h: ["Old Kettle Zyx", "Old Lamp Qwv"]
export_names.history_names = lambda h: ["Guest Tablet Nuu", "Removed Fan Okk"]
export_zip.passive_store.snapshot = lambda: {}

anon = anonymize.Anonymizer()
anon.add_names(["quorvax-gate"])              # already known from a card (the router)
export_zip._add_kept_names(anon)
groups = [["quorvax-gate", "zellit-heater", "brimlo-plug-77"], ["Plumwood", "Garden Things", "Cameras Barn"],
          ["Old Kettle Zyx", "Old Lamp Qwv"], ["Guest Tablet Nuu", "Removed Fan Okk"]]
for names in groups:
    labels = [anon.text(n) for n in names]
    assert all(lab != n for lab, n in zip(labels, names)), ("every name is hidden", labels)
    assert len(set(labels)) == len(names), ("one placeholder each, not one for all", dict(zip(names, labels)))
print("ALL OK")
