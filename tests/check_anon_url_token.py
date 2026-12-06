# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A long opaque value in the query string of an address (a guest portal's "ec=...", a session "sid=..."), in the export for analysis: it is
hidden like a password (the name of the parameter stays, the value becomes ***), in a page title, in a log line, in parsed JSON; the final
check finds one left readable. Short or plain values (a page number, a language, a MAC already masked, another address) stay as they are.
Found in an export of 06/12: the title of a redirect to a guest portal carried its token. All values here are invented.
    python tests/check_anon_url_token.py"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.export import anonymize  # noqa: E402

TOK = "Qz7_kP2xVb9LmN4tRw8yHc1sJd6fGa3eUo5iZq0XvBn7MkL2pT9rWy4"
SID = "a91f3c07d2e84b6f9c1d5e0b7a2f4c8d"
title = "Did not follow redirect to http://10.9.8.1:8880/guest/s/default/?ap=00:11:22:33:44:55&ec=" + TOK + "&page=2&lang=en"
a = anonymize.Anonymizer()
out = a.text(title)
assert TOK not in out and "ec=***" in out, out
assert "page=2" in out and "lang=en" in out and "/guest/s/" in out, out
out2 = a.text("login at http://203.0.113.9/portal?sid=" + SID + "&next=http://example.org/")
assert SID not in out2 and "sid=***" in out2 and "&next=http://" in out2, out2
data = a.data({"title": title, "web": {"url": "http://10.9.8.1/?ec=" + TOK}})
assert TOK not in json.dumps(data), data
# not a token: short values, words, numbers
for keep in ("http://h/?q=router&page=12", "http://h/?id=12345678&mode=list", "http://h/?ap=x"):
    assert "***" not in a.text(keep), (keep, a.text(keep))

# the final check: one left readable is found, and repaired
fresh = anonymize.Anonymizer()
leaks = fresh.leak_items(json.dumps({"title": "x?ec=" + TOK}))
assert any(v == TOK for _, v in leaks), leaks
text, fixed, rest = fresh.repair(json.dumps({"title": "x?ec=" + TOK}))
assert TOK not in text and rest == [], (text, rest)
print("check_anon_url_token: ok")
