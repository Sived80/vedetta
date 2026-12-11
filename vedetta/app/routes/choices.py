# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A type, family or finer kind chosen by hand must be one the page offers: the same check for a card (device_routes) and for a device only seen
by Home Assistant (passive_routes)."""
from fastapi import HTTPException

from .. import device_groups
from ..ha import ha_data

# the check of each key and the answer (400) when the value is not one of them
_CHOICES = {"type": (lambda v: v in ha_data.TYPE_ORDER + ("generic",), "Tipo non valido"),
            "family": (lambda v: v in device_groups.ALL_FAMILIES, "Famiglia non valida"),
            "kind": (lambda v: v in ha_data.kind_ids(), "Tipo di dispositivo non valido")}


def check_choice(key: str, value: str | None) -> None:
    """Raises 400 when `value` is not allowed for `key`; an empty value (back to automatic) and a key without a list (the brand) always pass."""
    valid, refusal = _CHOICES.get(key, (None, None))
    if value and valid and not valid(value):
        raise HTTPException(400, refusal)
