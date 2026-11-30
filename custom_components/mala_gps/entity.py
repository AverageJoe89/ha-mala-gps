"""Shared base entity for Mala GPS."""
from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import MalaCoordinator


class MalaBaseEntity(CoordinatorEntity[MalaCoordinator]):
    """Common device info / data access for one tracker."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: MalaCoordinator, id_obj: int) -> None:
        super().__init__(coordinator)
        self._id_obj = id_obj

    @property
    def _entry(self) -> dict[str, Any] | None:
        return self.coordinator.data.get(self._id_obj)

    @property
    def _asset(self) -> dict[str, Any]:
        entry = self._entry or {}
        return entry.get("asset", {}) or {}

    @property
    def _position(self) -> dict[str, Any] | None:
        entry = self._entry or {}
        return entry.get("position")

    @property
    def _state(self) -> dict[str, Any]:
        """Live telemetry field map (battery, charger, temperature, ...)."""
        entry = self._entry or {}
        return entry.get("state") or {}

    @property
    def available(self) -> bool:
        return super().available and self._entry is not None

    @property
    def device_info(self) -> DeviceInfo:
        asset = self._asset
        unit = (asset.get("units") or [{}])[0]
        return DeviceInfo(
            identifiers={(DOMAIN, str(self._id_obj))},
            name=asset.get("name") or f"Mala {self._id_obj}",
            manufacturer=MANUFACTURER,
            model=unit.get("typUnit"),
            serial_number=unit.get("serNum"),
        )
