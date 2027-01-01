"""Select platform for Mala GPS: the tracker's operating mode.

Switching the mode changes how often the tracker reports (and, for Live mode,
puts it in a short high-frequency window). The tracker applies the change on
its next check-in, so the shown mode can lag the selection by a poll or more.

WARNING: "Power off" switches the tracker off completely. It can then only be
turned back on by physically placing it on its recharging mat - there is no
network command that can wake it. It is included because the modes were
requested in full; treat selecting it with care.
"""
from __future__ import annotations

import logging
import time

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_call_later

from .api import MalaApiError
from .const import DOMAIN, FIELD_ACTIVE_TEMPLATE, MODE_BY_TEMPLATE, MODES
from .coordinator import MalaCoordinator
from .entity import MalaBaseEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: MalaCoordinator = hass.data[DOMAIN][entry.entry_id]
    # The mode presets in const.MODES were captured from an NCL31E-1 ANIMAL
    # tracker. templateIds are not confirmed to mean the same thing on bike /
    # equipment trackers, so only offer the Mode select for animal trackers.
    entities = []
    for id_obj, entry_data in coordinator.data.items():
        asset = entry_data.get("asset") or {}
        profile_type = (asset.get("profile") or {}).get("type")
        if profile_type == "ANIMAL":
            entities.append(MalaModeSelect(coordinator, id_obj))
    async_add_entities(entities)


class MalaModeSelect(MalaBaseEntity, SelectEntity):
    """Selects the tracker's operating / reporting-frequency mode."""

    _attr_translation_key = "mode"
    _attr_icon = "mdi:map-marker-radius"
    _attr_options = list(MODES)

    # Seconds to keep showing the just-selected mode before trusting telemetry
    # again. The device acks ~3 s after the POST, but a normal poll is 300 s.
    _OPTIMISTIC_TTL = 45

    def __init__(self, coordinator: MalaCoordinator, id_obj: int) -> None:
        super().__init__(coordinator, id_obj)
        self._attr_unique_id = f"{DOMAIN}_{id_obj}_mode"
        self._optimistic_option: str | None = None
        self._optimistic_expires = 0.0

    @property
    def current_option(self) -> str | None:
        """The tracker's active mode, or None if it is one we don't model.

        After a selection we show the requested mode optimistically until
        telemetry catches up (the tracker acks a few seconds later), so the
        dropdown doesn't snap back to the old mode in the meantime.
        """
        if self._optimistic_option is not None:
            return self._optimistic_option
        return self._mode_from_telemetry()

    def _mode_from_telemetry(self) -> str | None:
        raw = self._state.get(FIELD_ACTIVE_TEMPLATE)
        try:
            template_id = int(raw)
        except (TypeError, ValueError):
            return None
        return MODE_BY_TEMPLATE.get(template_id)

    @callback
    def _handle_coordinator_update(self) -> None:
        """Drop the optimistic value once telemetry agrees (or it expires)."""
        if self._optimistic_option is not None:
            agreed = self._mode_from_telemetry() == self._optimistic_option
            if agreed or time.monotonic() >= self._optimistic_expires:
                self._optimistic_option = None
        super()._handle_coordinator_update()

    async def async_select_option(self, option: str) -> None:
        template_id = MODES.get(option)
        if template_id is None:
            raise ValueError(f"Unknown Mala mode: {option}")
        try:
            await self.coordinator.client.async_set_mode(self._id_obj, template_id)
        except MalaApiError as err:
            raise HomeAssistantError(f"Could not change Mala mode: {err}") from err
        _LOGGER.debug(
            "Mala GPS: requested mode %r for %s (applies on next check-in)",
            option, self._id_obj,
        )
        # Show the requested mode right away; the tracker acks a few seconds
        # later. Refresh once after the ack window so telemetry confirms it
        # (or reverts the display if the device didn't take the command).
        self._optimistic_option = option
        self._optimistic_expires = time.monotonic() + self._OPTIMISTIC_TTL
        self.async_write_ha_state()
        async_call_later(self.hass, 12, self._confirm_mode)

    @callback
    def _confirm_mode(self, _now) -> None:
        self.hass.async_create_task(self.coordinator.async_request_refresh())
