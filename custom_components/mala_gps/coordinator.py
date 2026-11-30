"""Data update coordinator for Mala GPS."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import MalaApiClient, MalaApiError, MalaAuthError
from .const import DOMAIN, MAX_HISTORY_HOURS

_LOGGER = logging.getLogger(__name__)


class MalaCoordinator(DataUpdateCoordinator[dict[int, dict[str, Any]]]):
    """Fetches the asset list and the latest position for each tracker."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: MalaApiClient,
        scan_interval: int,
        history_hours: int,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )
        self.entry = entry
        self.client = client
        # idObj -> { "asset": <summary dict>, "position": {la,lo,sp,dt} | None }
        self.data: dict[int, dict[str, Any]] = {}
        self._warned_empty: set[int] = set()
        self._history_hours = history_hours
        self._seed_tried: set[int] = set()

    async def _async_update_data(self) -> dict[int, dict[str, Any]]:
        try:
            summary = await self.client.async_get_summary()
        except MalaAuthError as err:
            raise UpdateFailed(f"authentication failed: {err}") from err
        except MalaApiError as err:
            raise UpdateFailed(str(err)) from err
        assets = summary.get("assets", [])
        id_account = summary.get("pkUser")

        # Live telemetry (battery/charger/temperature) over the event socket.
        # Best-effort: a failure here must not break position updates.
        states: dict[str, dict[str, Any]] = {}
        if id_account is not None:
            try:
                states = await self.client.async_get_device_state(id_account)
            except MalaApiError as err:
                _LOGGER.debug("Mala GPS: device-state fetch failed: %s", err)

        result: dict[int, dict[str, Any]] = {}
        for asset in assets:
            id_obj = asset.get("idObj")
            if id_obj is None:
                continue
            position = None
            try:
                position = await self.client.async_get_latest_position(
                    id_obj, self._history_hours
                )
            except MalaApiError as err:
                _LOGGER.warning("Mala GPS: position fetch failed for %s: %s", id_obj, err)
                # keep previous position if we had one
                prev = self.data.get(id_obj) if self.data else None
                if prev:
                    position = prev.get("position")
            else:
                if position is None:
                    prev = self.data.get(id_obj) if self.data else None
                    if prev and prev.get("position"):
                        # normal with a short window: keep the last known fix
                        position = prev.get("position")
                        _LOGGER.debug(
                            "Mala GPS: no new position for %s in the last %s h, keeping last fix",
                            id_obj, self._history_hours,
                        )
                    else:
                        # Nothing known yet (e.g. right after a restart): look back
                        # as far as the API allows, once, so the map isn't empty.
                        position = await self._async_seed_position(id_obj)
                        if position is None and id_obj not in self._warned_empty:
                            _LOGGER.warning(
                                "Mala GPS: no position reported for %s in the last %s hours; "
                                "it will appear after the tracker's next report",
                                id_obj, MAX_HISTORY_HOURS,
                            )
                            self._warned_empty.add(id_obj)
                else:
                    self._warned_empty.discard(id_obj)
                    _LOGGER.debug("Mala GPS: latest position for %s at %s", id_obj, position.get("dt"))
            state = states.get(str(id_obj))
            if state is None and self.data.get(id_obj):
                # keep last known telemetry if this poll didn't include it
                state = self.data[id_obj].get("state")
            result[id_obj] = {"asset": asset, "position": position, "state": state}
        return result

    async def _async_seed_position(self, id_obj: int) -> dict[str, Any] | None:
        """One-time wide lookback for a tracker with no known position."""
        if id_obj in self._seed_tried or self._history_hours >= MAX_HISTORY_HOURS:
            return None
        self._seed_tried.add(id_obj)
        try:
            position = await self.client.async_get_latest_position(
                id_obj, MAX_HISTORY_HOURS
            )
        except MalaApiError as err:
            _LOGGER.warning("Mala GPS: startup lookback failed for %s: %s", id_obj, err)
            return None
        if position is not None:
            _LOGGER.debug(
                "Mala GPS: seeded %s from the last %s h (fix at %s)",
                id_obj, MAX_HISTORY_HOURS, position.get("dt"),
            )
        return position
