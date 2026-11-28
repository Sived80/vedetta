# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Plural forms (19/11 review): Czech counts 1 / 2-4 / 5+ ("1 nové zařízení", "3 nová zařízení", "5 nových zařízení"); the server picks
«_few» for 2-4 in Czech, the other languages stay with one and other. The page does the same with Intl.PluralRules (check_plural_ui.js)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import i18n  # noqa: E402

cs = [i18n.translate("cs", "settings.new_devices", n=n) for n in (1, 3, 5, 22)]
assert cs == ["1 nové zařízení v síti", "3 nová zařízení v síti", "5 nových zařízení v síti", "22 nových zařízení v síti"], cs
assert [i18n.plural_of(n, "cs") for n in (0, 1, 2, 4, 5, 12)] == ["other", "one", "few", "few", "other", "other"]
assert [i18n.plural_of(n, "ru") for n in (1, 3, 5, 11, 21, 22, 25, 21.0, -2, 1.5)] == ["one", "few", "many", "many", "one", "few", "many", "one", "few", "other"]
assert [i18n.translate("ru", "settings.new_devices", n=n) for n in (1, 3, 5, 11, 21, 22, 25)] == [
    "1 новое устройство в сети", "3 новых устройства в сети", "5 новых устройств в сети", "11 новых устройств в сети",
    "21 новое устройство в сети", "22 новых устройства в сети", "25 новых устройств в сети",
]
assert [i18n.plural_of(n, lang) for lang in ("en", "it", "de") for n in (1, 3)] == ["one", "other"] * 3
en = [i18n.translate("en", "settings.new_devices", n=n) for n in (1, 3)]
assert "1 " in en[0] and "3 " in en[1] and en[0] != en[1], en
assert [i18n.plural_of(n, "fr") for n in (0, 1, 2, 5)] == ["one", "one", "other", "other"]
fr = [i18n.translate("fr", "settings.new_devices", n=n) for n in (0, 1, 3)]
assert fr == ["0 nouvel appareil sur le réseau", "1 nouvel appareil sur le réseau", "3 nouveaux appareils sur le réseau"], fr
print("ALL OK")
