# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""With a window open (any <dialog> of the page) the home page behind it does not scroll: the wheel of the mouse moves only the window.
Before, only Networks and Alerts locked the page, so a scroll in Settings, a card, the Flows... reached the home page under them.
And a scroll that reaches the end of a window, a menu or a list in a pop-up stops there (overscroll-behavior: contain), it is never passed
on to the page. Reads the style sheets of the page as the server sends them."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS_DIR = ROOT / "vedetta" / "app" / "frontend" / "ha" / "css"
TEMPLATE = ROOT / "vedetta" / "app" / "templates" / "ha.html"

css = "\n".join(p.read_text(encoding="utf-8") for p in sorted(CSS_DIR.glob("*.css")))
css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
failed = 0


def check(cond, msg):
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    if not cond:
        failed += 1


def rules_for(selector_re):
    """The bodies of the rules whose selector list matches selector_re."""
    out = []
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        if re.search(selector_re, m.group(1)):
            out.append(m.group(2))
    return out


lock = [b for b in rules_for(r"html:has\(\s*dialog\[open\]\s*\)") if re.search(r"overflow\s*:\s*hidden", b)]
check(bool(lock), "html:has(dialog[open]) { overflow: hidden }: every open window locks the page behind it")
dialogs = re.findall(r"<dialog\b[^>]*\bid=\"([^\"]+)\"", TEMPLATE.read_text(encoding="utf-8"))
check(len(dialogs) >= 10, "the windows of the page are <dialog> elements: " + ", ".join(dialogs))

sels = []
for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
    if re.search(r"overscroll-behavior\s*:\s*contain", m.group(2)):
        sels.append(m.group(1).strip())
joined = " ".join(sels)
for name in ["dialog", ".menu", ".sel-list", ".type-menu", ".al-menu"]:
    check(name in joined, "a scroll at the end of " + name + " stops there (overscroll-behavior: contain)")

print("ALL OK" if not failed else "FAILED: %d" % failed)
sys.exit(1 if failed else 0)
