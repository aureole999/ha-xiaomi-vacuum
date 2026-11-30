"""
Spec for the Xiaomi Robot Vacuum 6 Max — ``xiaomi.vacuum.pv11gl``.

Source: ``urn:miot-spec-v2:device:vacuum:0000A006:xiaomi-pv11gl:1`` (the only
published revision).

The vacuum-service layout is the X20 Max's (``d109gl.py``): the drafts of the
two published specs map every property and action this integration reads or
invokes to the same SIID/PIID/AIID, including the live ``Fault Ids`` list
(2/66), the room information (2/16) and the direct room sweep (2/16, input
2/15). The retail 6 Max ships with an auto-empty, mop-washing and drying dock,
so the dock actions and settings are kept. It differs from the X20 Max in:

- no mop-only job: the spec publishes no ``start-mop`` action (2/5), and the
  sweep/mop type (2/4) has no ``mop`` value (2), so neither is offered
- the mop status (2/11) is published as a real ``bool``
- status publishes 24 GoChargeInStationAssistingCleaning on top of the X20
  Max's codes. 25 SelfChecking, 26 Summoning and 27 SweepSummoning have no
  slug yet and stay unmapped, so the activity is unknown while the robot
  reports them
- the room information (2/16) is a list of room objects under ``room_attrs``
  (``{"room_attrs": [{"id": 4, "room_name": "...", ...}, ...]}``), as a
  physical unit published it

A physical unit honoured the direct room sweep on 30 November 2026: invoking
2/16 with the room id ``"4"`` on 2/15 started a room clean, the clean type
(2/5) switched to room cleaning and the current cleaning config (2/40)
reported ``{"rooms": [4], ...}``.

The spec also publishes the drying time left (2/90), a roller brush (SIID 24)
and detergent, dust bag and hot-water settings the X20 Max spec does not wire.
They are left out until a feature adds them, and the fault history waits for
the cloud message feed of a physical unit.
"""

from __future__ import annotations

from dataclasses import replace

from .d109gl import D109GL
from .property import Property
from .status_slug import StatusSlug

_ACTIONS = replace(D109GL.actions, start_mop=None)

_STATUS: dict[int, StatusSlug] = {
    **D109GL.status,
    24: StatusSlug.GO_CHARGE_IN_STATION_ASSISTING_CLEANING,
}

PV11GL = replace(
    D109GL,
    model="xiaomi.vacuum.pv11gl",
    name="Xiaomi Robot Vacuum 6 Max",
    # The X20 Max files its faults under event 2.3 in the cloud message feed;
    # not yet observed on a 6 Max, so the fault history stays off.
    fault_event=None,
    actions=_ACTIONS,
    status=_STATUS,
    property_mapping={
        **D109GL.property_mapping,
        Property.MOP_STATUS: {"siid": 2, "piid": 11, "boolean": True},
    },
    sweep_mop_types={
        name: value for name, value in D109GL.sweep_mop_types.items() if name != "mop"
    },
)
