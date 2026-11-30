"""Binary sensor platform for Mala GPS (charging state)."""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, FIELD_CHARGER, FIELD_LOW_POWER
from .coordinator import MalaCoordinator
from .entity import MalaBaseEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: MalaCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[BinarySensorEntity] = []
    for id_obj in coordinator.data:
        entities.append(MalaChargingSensor(coordinator, id_obj))
        entities.append(MalaLowPowerSensor(coordinator, id_obj))
    async_add_entities(entities)


class MalaChargingSensor(MalaBaseEntity, BinarySensorEntity):
    """Whether the tracker is on its charger."""

    _attr_translation_key = "charging"
    _attr_device_class = BinarySensorDeviceClass.BATTERY_CHARGING
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: MalaCoordinator, id_obj: int) -> None:
        super().__init__(coordinator, id_obj)
        self._attr_unique_id = f"{DOMAIN}_{id_obj}_charging"

    @property
    def is_on(self) -> bool | None:
        val = self._state.get(FIELD_CHARGER)
        if val is None:
            return None
        return str(val).upper() == "T"


class MalaLowPowerSensor(MalaBaseEntity, BinarySensorEntity):
    """Whether the tracker is in its low-power (power-saving) mode."""

    _attr_translation_key = "low_power"
    _attr_icon = "mdi:power-sleep"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: MalaCoordinator, id_obj: int) -> None:
        super().__init__(coordinator, id_obj)
        self._attr_unique_id = f"{DOMAIN}_{id_obj}_low_power"

    @property
    def is_on(self) -> bool | None:
        val = self._state.get(FIELD_LOW_POWER)
        if val is None:
            return None
        try:
            return int(val) == 1
        except (TypeError, ValueError):
            return None
