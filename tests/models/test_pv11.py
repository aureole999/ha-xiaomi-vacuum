"""End-to-end behaviour for the 6 Max (xiaomi.vacuum.pv11gl) model.

The 6 Max shares the X20 Max's vacuum-service layout and dock, so it keeps the
dock buttons and routes room cleaning through the direct
start-vacuum-room-sweep action. It has no mop-only job, publishes status 24 on
top of the X20 Max's codes, and lists its rooms as objects under
``room_attrs``.
"""

from __future__ import annotations

from homeassistant.components.vacuum import Segment
from homeassistant.components.vacuum.const import VacuumActivity
from homeassistant.config_entries import ConfigEntryState
from xiaomi_vacuum_sdk import ActionAddress

from custom_components.xiaomi_vacuum.spec import (
    PV11GL,
    DirectRoomSweep,
    EntityKey,
    FaultIdsReading,
    Property,
)

_MODEL = "xiaomi.vacuum.pv11gl"


async def test_pv11_setup_loads(hass, setup_model):
    entry, _device = await setup_model(_MODEL)
    assert entry.state == ConfigEntryState.LOADED


async def test_pv11_picks_the_right_spec(hass, setup_model):
    entry, _device = await setup_model(_MODEL)
    spec = entry.runtime_data.spec
    assert spec is PV11GL
    assert spec.model == _MODEL
    assert isinstance(spec.fault_reading, FaultIdsReading)
    assert spec.room_cleaning == DirectRoomSweep({"siid": 2, "aiid": 16, "in_piid": 15})
    assert EntityKey.DUST_ARREST_BUTTON in spec.entities
    assert EntityKey.START_MOP_WASH_BUTTON in spec.entities


async def test_pv11_has_no_mop_only_job(hass, setup_model):
    entry, _device = await setup_model(_MODEL)
    spec = entry.runtime_data.spec
    assert spec.actions.start_mop is None
    assert "start_mop" not in spec.send_commands
    assert "mop" not in spec.sweep_mop_types
    select = hass.states.get("select.6_max_cleanup_mode")
    assert select is not None
    assert "mop" not in select.attributes["options"]


async def test_pv11_reads_the_mop_status_as_a_bool(hass, setup_model):
    _entry, _device = await setup_model(_MODEL)
    assert PV11GL.property_mapping[Property.MOP_STATUS] == {
        "siid": 2,
        "piid": 11,
        "boolean": True,
    }


async def test_pv11_status_24_returns_to_the_dock(hass, setup_model):
    entry, _device = await setup_model(_MODEL)
    assert entry.runtime_data.spec.status_to_activity[24] == VacuumActivity.RETURNING


async def test_pv11_parses_the_room_attrs_object_list(hass, setup_model):
    _entry, _device = await setup_model(_MODEL)
    entity = hass.data["entity_components"]["vacuum"].get_entity("vacuum.6_max")
    assert await entity.async_get_segments() == [
        Segment(id="4", name="客厅"),
        Segment(id="5", name="玄关"),
    ]


async def test_pv11_clean_segments_uses_the_direct_room_sweep(hass, setup_model):
    entry, device = await setup_model(_MODEL)
    device.call_action.reset_mock()
    await entry.runtime_data.client.async_clean_segments(["4", "5"])
    device.call_action.assert_any_call(
        ActionAddress(siid=2, aiid=16), [{"piid": 15, "value": "4,5"}]
    )


async def test_pv11_worry_free_clean_mode_select(hass, setup_model):
    from homeassistant.helpers.entity_registry import async_get
    from xiaomi_vacuum_sdk import PropertyAddress

    _entry, device = await setup_model(_MODEL)
    entity_id = "select.6_max_worry_free_clean_mode"
    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == "standard"
    assert state.attributes["options"] == ["silent", "deep", "standard", "butler"]
    assert async_get(hass).async_get(entity_id).entity_category is None

    device.set_property.reset_mock()
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": entity_id, "option": "butler"},
        blocking=True,
    )
    device.set_property.assert_called_once_with(PropertyAddress(siid=2, piid=83), 3)
    assert hass.states.get(entity_id).state == "butler"


async def test_pv11_sweep_carpet_first_switch(hass, setup_model):
    from homeassistant.const import EntityCategory
    from homeassistant.helpers.entity_registry import async_get
    from xiaomi_vacuum_sdk import PropertyAddress

    _entry, device = await setup_model(_MODEL)
    entity_id = "switch.6_max_sweep_carpets_first"
    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == "on"
    assert async_get(hass).async_get(entity_id).entity_category is EntityCategory.CONFIG

    device.set_property.reset_mock()
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": entity_id}, blocking=True
    )
    device.set_property.assert_called_once()
    assert device.set_property.call_args.args == (
        PropertyAddress(siid=2, piid=78),
        False,
    )
    assert hass.states.get(entity_id).state == "off"


async def test_pv11_carpet_first_notice_does_not_force_error(hass, setup_model):
    """Prompt 100051 shows on the error sensors without forcing vacuum ERROR."""
    entry, _device = await setup_model(_MODEL)
    coord = entry.runtime_data.coordinator
    coord.async_set_updated_data(
        {
            **coord.data,
            "status": 4,
            "fault": 100051,
            "raw_fault_codes": [100051],
        }
    )
    await hass.async_block_till_done()
    assert hass.states.get("vacuum.6_max").state == VacuumActivity.CLEANING
    assert hass.states.get("sensor.6_max_error_code").state == "100051"
