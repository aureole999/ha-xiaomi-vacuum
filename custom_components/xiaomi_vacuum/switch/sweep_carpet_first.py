"""Sweep-carpet-first switch."""

from __future__ import annotations

from ..spec import Property  # noqa: TID252
from .base import _XiaomiVacuumSwitch


class XiaomiVacuumSweepCarpetFirstSwitch(_XiaomiVacuumSwitch):
    """Vacuums carpets first before mopping so the mop pads stay dry on them."""

    _attr_translation_key = "sweep_carpet_first"

    _property_name = Property.SWEEP_CARPET_FIRST
