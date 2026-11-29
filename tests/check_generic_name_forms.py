# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A generic name is generic however it is written (issue #85): an Echo announces its Spotify service as "SpotifyConnect" (no space), and mDNS
adds " #3" when several Echos announce the same name; the generic list only knew "spotify connect". Names are now compared without spaces,
dashes, underscores and dots on both sides, so "SpotifyConnect", "Spotify-Connect" and "spotify_connect #3" are generic too; a real name
that only contains those letters inside a longer name stays a name, and the one-character entries ("-", "*") still match only themselves."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "vedetta"))
from app.recognition.naming import clean_name  # noqa: E402

failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    if not cond:
        failed += 1


for raw in ("SpotifyConnect", "SpotifyConnect #3", "Spotify-Connect", "spotify_connect (2)", "Spotify Connect", "Un-Known"):
    check(clean_name(raw) is None, "generic, however written: %r -> %r" % (raw, clean_name(raw)))
for raw in ("SpotifyConnect Kitchen", "Kitchen Spotify Connect", "Devicehub", "Hostel printer", "Nonetheless"):
    check(clean_name(raw) is not None, "a real name that only contains those letters stays: %r -> %r" % (raw, clean_name(raw)))
check(clean_name("A-B") is not None, "a short real name with a dash stays (the '-' entry matches only itself)")

print("FAILED: %d" % failed if failed else "ALL OK")
sys.exit(1 if failed else 0)
