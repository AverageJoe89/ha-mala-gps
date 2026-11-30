"""Thin async client for the NAM system / Mala GPS cloud API."""
from __future__ import annotations

import base64
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import aiohttp

from .const import (
    CLIENT_ID,
    CLIENT_SECRET,
    LOCS_URL,
    SUMMARY_URL,
    TOKEN_URL,
    USER_AGENT,
)

_LOGGER = logging.getLogger(__name__)

_BASIC = "Basic " + base64.b64encode(
    f"{CLIENT_ID}:{CLIENT_SECRET}".encode()
).decode()


# Largest range per positions request that the server always accepts.
_CHUNK = timedelta(hours=24)


class MalaAuthError(Exception):
    """Raised when login fails (bad credentials)."""


class MalaApiError(Exception):
    """Raised for other API/transport errors."""


def _iso_z(dt: datetime) -> str:
    """Format a UTC datetime as the API expects, e.g. 2026-11-30T14:46:57Z."""
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class MalaApiClient:
    """Handles authentication and data retrieval."""

    def __init__(
        self, session: aiohttp.ClientSession, email: str, password: str
    ) -> None:
        self._session = session
        self._email = email
        self._password = password
        self._access_token: str | None = None
        self._expires_at: float = 0.0

    # -- auth ---------------------------------------------------------------

    async def _login(self) -> None:
        data = {
            "grant_type": "password",
            "username": self._email,
            "password": self._password,
        }
        headers = {
            "Authorization": _BASIC,
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        try:
            async with self._session.post(
                TOKEN_URL, data=data, headers=headers
            ) as resp:
                body = await resp.text()
                if resp.status in (400, 401):
                    raise MalaAuthError(f"login rejected ({resp.status}): {body[:200]}")
                if resp.status != 200:
                    raise MalaApiError(f"token HTTP {resp.status}: {body[:200]}")
                payload = await _json(resp, body)
        except aiohttp.ClientError as err:
            raise MalaApiError(f"token request failed: {err}") from err

        self._access_token = payload["access_token"]
        # refresh a minute before expiry
        self._expires_at = time.time() + int(payload.get("expires_in", 3600)) - 60

    async def _ensure_token(self) -> str:
        if not self._access_token or time.time() >= self._expires_at:
            await self._login()
        assert self._access_token is not None
        return self._access_token

    async def async_validate(self) -> None:
        """Used by the config flow to verify credentials."""
        await self._login()

    # -- requests -----------------------------------------------------------

    async def _get(self, url: str, params: dict[str, Any] | None = None) -> Any:
        token = await self._ensure_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        try:
            async with self._session.get(url, params=params, headers=headers) as resp:
                body = await resp.text()
                if resp.status == 401:
                    # token might have been revoked; retry once with fresh login
                    await self._login()
                    headers["Authorization"] = f"Bearer {self._access_token}"
                    async with self._session.get(
                        url, params=params, headers=headers
                    ) as resp2:
                        body = await resp2.text()
                        if resp2.status != 200:
                            raise MalaApiError(f"GET {url} HTTP {resp2.status}: {body[:200]}")
                        return await _json(resp2, body)
                if resp.status != 200:
                    raise MalaApiError(f"GET {url} HTTP {resp.status}: {body[:200]}")
                return await _json(resp, body)
        except aiohttp.ClientError as err:
            raise MalaApiError(f"GET {url} failed: {err}") from err

    async def async_get_assets(self) -> list[dict[str, Any]]:
        """Return the list of trackers (assets) on the account."""
        data = await self._get(SUMMARY_URL)
        return data.get("assets", []) if isinstance(data, dict) else []

    async def async_get_latest_position(
        self, id_obj: int, hours: float = 1
    ) -> dict[str, Any] | None:
        """Return the most recent {la, lo, sp, dt} within the last `hours`, or None.

        The server rejects any request whose range touches more than two
        calendar dates ("Only 2 days range allowed"), so a 47-hour request fails
        while 24 hours always works. Longer windows are therefore fetched in
        24-hour chunks, newest first, stopping at the first chunk with data.
        """
        end = datetime.now(timezone.utc)
        remaining = timedelta(hours=hours)
        while remaining > timedelta(0):
            span = min(remaining, _CHUNK)
            start = end - span
            rec = await self._async_latest_between(id_obj, start, end)
            if rec is not None:
                return rec
            end = start
            remaining -= span
        return None

    async def _async_latest_between(
        self, id_obj: int, start: datetime, end: datetime
    ) -> dict[str, Any] | None:
        """Newest point between start and end (a range of at most 24 hours)."""
        params = {
            "id": id_obj,
            "timefrom": _iso_z(start),
            "timeto": _iso_z(end),
        }
        data = await self._get(LOCS_URL, params)
        if not isinstance(data, dict):
            return None
        points = data.get(str(id_obj)) or {}
        if not isinstance(points, dict) or not points:
            return None
        # keys are ISO timestamps; pick the newest by parsing dt
        best_key = None
        best_dt = None
        for key, rec in points.items():
            raw = rec.get("dt") if isinstance(rec, dict) else None
            try:
                parsed = datetime.fromisoformat(raw) if raw else datetime.fromisoformat(key)
            except (TypeError, ValueError):
                continue
            if best_dt is None or parsed > best_dt:
                best_dt, best_key = parsed, key
        if best_key is None:
            return None
        rec = dict(points[best_key])
        rec.setdefault("dt", best_key)
        return rec


async def _json(resp: aiohttp.ClientResponse, body: str) -> Any:
    import json

    try:
        return json.loads(body)
    except ValueError as err:
        raise MalaApiError(f"invalid JSON from {resp.url}: {body[:120]}") from err
