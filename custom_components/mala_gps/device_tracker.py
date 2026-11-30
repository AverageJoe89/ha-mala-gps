"""Device tracker platform for Mala GPS."""
from __future__ import annotations

from typing import Any

from homeassistant.components.device_tracker import SourceType, TrackerEntity
from homeassistant.config_entries import ConfigEntry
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
    async_add_entities(
        MalaDeviceTracker(coordinator, id_obj) for id_obj in coordinator.data
    )


class MalaDeviceTracker(MalaBaseEntity, TrackerEntity):
    """Represents the tracker's current location."""

    _attr_name = None  # use the device name
    _attr_icon = "mdi:map-marker"

    def __init__(self, coordinator: MalaCoordinator, id_obj: int) -> None:
        super().__init__(coordinator, id_obj)
        self._attr_unique_id = f"{DOMAIN}_{id_obj}_tracker"

    @property
    def source_type(self) -> SourceType:
        return SourceType.GPS

    @property
    def latitude(self) -> float | None:
        pos = self._position
        return float(pos["la"]) if pos and "la" in pos else None

    @property
    def longitude(self) -> float | None:
        pos = self._position
        return float(pos["lo"]) if pos and "lo" in pos else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        pos = self._position or {}
        attrs: dict[str, Any] = {}
        if "sp" in pos:
            attrs["speed"] = pos["sp"]
        if "dt" in pos:
            attrs["last_fix"] = pos["dt"]
        return attrs
