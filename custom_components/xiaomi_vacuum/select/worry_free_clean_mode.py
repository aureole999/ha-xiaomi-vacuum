"""Worry-free clean mode select entity."""

from __future__ import annotations

from ..spec import Property  # noqa: TID252
from .base import _XiaomiVacuumSelect


class XiaomiVacuumWorryFreeCleanModeSelect(_XiaomiVacuumSelect):
    """Select the preset cleaning mode (including AI butler mode)."""

    _attr_translation_key = "worry_free_clean_mode"
    _attr_entity_category = None

    _property_name = Property.WORRY_FREE_CLEAN_MODE

    @property
    def _slug_to_value(self) -> dict[str, int]:
        return dict(self.coordinator.spec.worry_free_clean_modes)
