"""Sensor platform for Mala GPS (speed and last fix time)."""
from __future__ import annotations

from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfSpeed
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import MalaCoordinator
from .entity import MalaBaseEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: MalaCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = []
    for id_obj in coordinator.data:
        entities.append(MalaSpeedSensor(coordinator, id_obj))
        entities.append(MalaLastFixSensor(coordinator, id_obj))
    async_add_entities(entities)


class MalaSpeedSensor(MalaBaseEntity, SensorEntity):
    """Speed reported with the latest position (assumed km/h)."""

    _attr_translation_key = "speed"
    _attr_icon = "mdi:speedometer"
    _attr_device_class = SensorDeviceClass.SPEED
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfSpeed.KILOMETERS_PER_HOUR

    def __init__(self, coordinator: MalaCoordinator, id_obj: int) -> None:
        super().__init__(coordinator, id_obj)
        self._attr_unique_id = f"{DOMAIN}_{id_obj}_speed"

    @property
    def native_value(self) -> float | None:
        pos = self._position
        if pos and "sp" in pos:
            try:
                return float(pos["sp"])
            except (TypeError, ValueError):
                return None
        return None


class MalaLastFixSensor(MalaBaseEntity, SensorEntity):
    """Timestamp of the most recent position fix."""

    _attr_translation_key = "last_fix"
    _attr_icon = "mdi:clock-outline"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: MalaCoordinator, id_obj: int) -> None:
        super().__init__(coordinator, id_obj)
        self._attr_unique_id = f"{DOMAIN}_{id_obj}_last_fix"

    @property
    def native_value(self) -> datetime | None:
        pos = self._position
        raw = pos.get("dt") if pos else None
        if not raw:
            return None
        try:
            return datetime.fromisoformat(raw)
        except (TypeError, ValueError):
            return None
