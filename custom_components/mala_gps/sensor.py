"""Sensor platform for Mala GPS (speed and last fix time)."""
from __future__ import annotations

from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    DISPLAY_MODES,
    DOMAIN,
    FIELD_ACTIVE_TEMPLATE,
    FIELD_BATTERY,
    FIELD_BATTERY_STATE,
    FIELD_LAST_CONTACT,
    FIELD_TEMPERATURE,
    MODE_BY_TEMPLATE,
)
from .coordinator import MalaCoordinator
from .entity import MalaBaseEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: MalaCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = []
    for id_obj, entry_data in coordinator.data.items():
        entities.append(MalaSpeedSensor(coordinator, id_obj))
        entities.append(MalaLastFixSensor(coordinator, id_obj))
        entities.append(MalaBatterySensor(coordinator, id_obj))
        entities.append(MalaTemperatureSensor(coordinator, id_obj))
        entities.append(MalaBatteryStateSensor(coordinator, id_obj))
        entities.append(MalaLastContactSensor(coordinator, id_obj))
        # Active-mode readout only where the mode templateIds are known
        # (captured for animal trackers; same gating as the Mode select).
        asset = entry_data.get("asset") or {}
        if (asset.get("profile") or {}).get("type") == "ANIMAL":
            entities.append(MalaActiveModeSensor(coordinator, id_obj))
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


class MalaBatterySensor(MalaBaseEntity, SensorEntity):
    """Tracker battery charge level (percent)."""

    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: MalaCoordinator, id_obj: int) -> None:
        super().__init__(coordinator, id_obj)
        self._attr_unique_id = f"{DOMAIN}_{id_obj}_battery"

    @property
    def native_value(self) -> int | None:
        val = self._state.get(FIELD_BATTERY)
        try:
            return int(val) if val is not None else None
        except (TypeError, ValueError):
            return None


class MalaTemperatureSensor(MalaBaseEntity, SensorEntity):
    """Tracker temperature."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: MalaCoordinator, id_obj: int) -> None:
        super().__init__(coordinator, id_obj)
        self._attr_unique_id = f"{DOMAIN}_{id_obj}_temperature"

    @property
    def native_value(self) -> float | None:
        val = self._state.get(FIELD_TEMPERATURE)
        try:
            return float(val) if val is not None else None
        except (TypeError, ValueError):
            return None


class MalaBatteryStateSensor(MalaBaseEntity, SensorEntity):
    """Reported battery state, e.g. HIGH / MEDIUM / LOW."""

    _attr_translation_key = "battery_state"
    _attr_icon = "mdi:battery-heart-variant"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: MalaCoordinator, id_obj: int) -> None:
        super().__init__(coordinator, id_obj)
        self._attr_unique_id = f"{DOMAIN}_{id_obj}_battery_state"

    @property
    def native_value(self) -> str | None:
        val = self._state.get(FIELD_BATTERY_STATE)
        return str(val) if val is not None else None


class MalaActiveModeSensor(MalaBaseEntity, SensorEntity):
    """The operating mode the tracker is currently in (from telemetry).

    This is the mode actually applied on the device, independent of any change
    still pending on the Mode select.
    """

    _attr_translation_key = "active_mode"
    _attr_icon = "mdi:map-marker-radius-outline"
    _attr_device_class = SensorDeviceClass.ENUM
    # Includes display-only modes (Geofence) the tracker can report but HA
    # can't set, so the reading is never "unknown".
    _attr_options = DISPLAY_MODES
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: MalaCoordinator, id_obj: int) -> None:
        super().__init__(coordinator, id_obj)
        self._attr_unique_id = f"{DOMAIN}_{id_obj}_active_mode"

    @property
    def native_value(self) -> str | None:
        raw = self._state.get(FIELD_ACTIVE_TEMPLATE)
        try:
            template_id = int(raw)
        except (TypeError, ValueError):
            return None
        return MODE_BY_TEMPLATE.get(template_id)


class MalaLastContactSensor(MalaBaseEntity, SensorEntity):
    """Timestamp of the tracker's last contact with the server."""

    _attr_translation_key = "last_contact"
    _attr_icon = "mdi:access-point-check"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: MalaCoordinator, id_obj: int) -> None:
        super().__init__(coordinator, id_obj)
        self._attr_unique_id = f"{DOMAIN}_{id_obj}_last_contact"

    @property
    def native_value(self) -> datetime | None:
        raw = self._state.get(FIELD_LAST_CONTACT)
        if not raw:
            return None
        try:
            return datetime.fromisoformat(raw)
        except (TypeError, ValueError):
            return None
