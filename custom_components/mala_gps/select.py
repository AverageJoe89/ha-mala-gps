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
from .const import (
    DOMAIN,
    FIELD_ACTIVE_TEMPLATE,
    MODE_BY_TEMPLATE,
    MODE_GEOFENCE,
    MODES,
)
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
    # Only the settable modes appear in the dropdown. Display-only modes such
    # as Geofence (set from the Mala app) are shown by the Active mode sensor,
    # not here; while the tracker is in one, this select reads blank.
    _attr_options = list(MODES)

    # A mode change is applied on the tracker's next check-in. When the tracker
    # is idle that can queue for a while, so we remember the requested mode and
    # expose it as "pending" until telemetry confirms the tracker adopted it.
    # The cap just stops a lost command from showing pending forever.
    _PENDING_MAX = 6 * 3600  # seconds

    def __init__(self, coordinator: MalaCoordinator, id_obj: int) -> None:
        super().__init__(coordinator, id_obj)
        self._attr_unique_id = f"{DOMAIN}_{id_obj}_mode"
        self._pending_option: str | None = None
        self._pending_until = 0.0

    @property
    def current_option(self) -> str | None:
        """The selected mode: a pending choice if one is outstanding, else the
        mode the tracker is actually in.

        Once you pick a mode the select keeps showing it (even while the change
        is still queued on an idle tracker). Whether that choice has actually
        taken effect is exposed via the ``pending`` / ``active_mode``
        attributes, and the separate diagnostic "Active mode" sensor always
        shows the real, applied mode.

        A display-only mode such as Geofence (set from the Mala app) is not a
        settable option, so it isn't reported here — the select reads blank and
        the Active mode sensor shows it instead.
        """
        if self._pending_option is not None:
            return self._pending_option
        mode = self._mode_from_telemetry()
        return mode if mode in MODES else None

    def _mode_from_telemetry(self) -> str | None:
        raw = self._state.get(FIELD_ACTIVE_TEMPLATE)
        try:
            template_id = int(raw)
        except (TypeError, ValueError):
            return None
        return MODE_BY_TEMPLATE.get(template_id)

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Active mode, plus any mode still waiting to take effect.

        ``pending_mode`` is a change requested from HA that the tracker has not
        adopted yet (it applies on the next check-in, which can lag when the
        tracker is idle); it clears automatically once telemetry confirms.
        """
        return {
            "active_mode": self._mode_from_telemetry(),
            "pending_mode": self._pending_option,
            "pending": self._pending_option is not None,
        }

    @callback
    def _handle_coordinator_update(self) -> None:
        """Clear the pending mode once telemetry shows the tracker adopted it."""
        if self._pending_option is not None:
            confirmed = self._mode_from_telemetry() == self._pending_option
            if confirmed or time.monotonic() >= self._pending_until:
                self._pending_option = None
        super()._handle_coordinator_update()

    async def async_select_option(self, option: str) -> None:
        template_id = MODES.get(option)
        if template_id is None:
            if option == MODE_GEOFENCE:
                raise HomeAssistantError(
                    "Geofence mode can't be set from Home Assistant — "
                    "change it in the Mala app (it needs a zone binding)."
                )
            raise ValueError(f"Unknown Mala mode: {option}")
        try:
            await self.coordinator.client.async_set_mode(self._id_obj, template_id)
        except MalaApiError as err:
            raise HomeAssistantError(f"Could not change Mala mode: {err}") from err
        _LOGGER.debug(
            "Mala GPS: requested mode %r for %s (applies on next check-in)",
            option, self._id_obj,
        )
        # If the tracker is already in this mode nothing is pending; otherwise
        # mark it pending until telemetry confirms the switch.
        if option == self._mode_from_telemetry():
            self._pending_option = None
        else:
            self._pending_option = option
            self._pending_until = time.monotonic() + self._PENDING_MAX
        self.async_write_ha_state()
        # Re-check soon after the usual ack window so a quick switch clears the
        # pending flag without waiting for the next regular poll.
        async_call_later(self.hass, 12, self._confirm_mode)

    @callback
    def _confirm_mode(self, _now) -> None:
        self.hass.async_create_task(self.coordinator.async_request_refresh())
