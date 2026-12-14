"""Data coordinator for the Changzhou Towngas integration."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import CzApiError, CzAuthError, CzTowngasApi
from .const import (
    CONF_CUSTID,
    CONF_SCAN_INTERVAL_HOURS,
    DEFAULT_SCAN_INTERVAL_HOURS,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


class CzTowngasCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetch bills, daily usage and tier data."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        api: CzTowngasApi,
        sysid: str,
        custid: str,
    ) -> None:
        hours = entry.options.get(
            CONF_SCAN_INTERVAL_HOURS, DEFAULT_SCAN_INTERVAL_HOURS
        )
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(hours=hours),
        )
        self.api = api
        self.sysid = sysid
        self.custid = custid

    async def _async_update_data(self) -> dict[str, Any]:
        now = dt_util.now()
        month_key = f"{now.year % 100}年{now.month}月"

        try:
            bill_resp = await self.api.bill_list(self.sysid, self.custid, now.year)
            history = bill_resp.get("sumlist")
            if not isinstance(history, list):
                history = []
            latest = history[0] if history else {}

            detail: dict[str, Any] = {}
            if latest.get("lastreadingtime") and latest.get("currreadingtime"):
                try:
                    detail = await self.api.bill_detail(
                        self.sysid,
                        self.custid,
                        latest["lastreadingtime"],
                        latest["currreadingtime"],
                    )
                except CzAuthError:
                    raise
                except CzApiError as err:
                    _LOGGER.debug("Bill detail unavailable: %s", err)

            daily_resp, step_resp, arrears_resp = await asyncio.gather(
                self.api.daily_gas(self.sysid, self.custid, month_key),
                self.api.step_gas(self.sysid, self.custid),
                self.api.arrears(self.sysid, self.custid),
            )
        except CzAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except CzApiError as err:
            raise UpdateFailed(str(err)) from err

        presaving = detail.get("presavinginfo") or {}
        daily = daily_resp.get("dailygaslist") or []

        return {
            "latest": latest,
            "history": history,
            "year_volume": bill_resp.get("sumvolume"),
            "year_amount": bill_resp.get("sumamount"),
            "detail": detail,
            "balance": presaving.get("presavingsum"),
            "next_saving": presaving.get("nextsavingsum"),
            "now_actual_pay": presaving.get("nowactualpay"),
            "late_fee": presaving.get("latefeesum"),
            # detail["arrears"] is the current bill amount, not debt; the
            # dedicated arrears service returns the real outstanding balance.
            "arrears": arrears_resp.get("gasamount"),
            "daily": daily,
            "step": step_resp,
            "today": now.date().isoformat(),
            "month_key": month_key,
        }
