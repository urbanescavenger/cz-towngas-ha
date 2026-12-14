"""Config and reauth flows for the Changzhou Towngas integration."""

from __future__ import annotations

import urllib.parse
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .api import CzApiError, CzAuthError, CzTowngasApi, build_ssl_context
from .const import (
    CONF_ACCOUNT_NAME,
    CONF_ADDRESS,
    CONF_CODE,
    CONF_CUSTID,
    CONF_METER_NO,
    CONF_SCAN_INTERVAL_HOURS,
    CONF_SYSID,
    DEFAULT_SCAN_INTERVAL_HOURS,
    DOMAIN,
    MAX_SCAN_INTERVAL_HOURS,
    MIN_SCAN_INTERVAL_HOURS,
    OAUTH_URL,
)


def extract_code(value: str) -> str:
    """Accept either a bare OAuth code or the full redirect URL."""
    value = value.strip()
    if "code=" in value:
        query = urllib.parse.urlparse(value).query or value.split("?", 1)[-1].split("#", 1)[0]
        return urllib.parse.parse_qs(query).get("code", [""])[0]
    return value


def _account_label(account: dict[str, Any]) -> str:
    custid = str(account.get("custid", ""))
    address = str(account.get("address") or "").strip()
    if address:
        return f"{custid} · {address}"
    return custid


class CzTowngasConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Add a gas account."""

    VERSION = 1
    MINOR_VERSION = 1

    def __init__(self) -> None:
        self._sysid: str = ""
        self._accounts: list[dict[str, Any]] = []

    async def _async_authenticate(self, code: str) -> list[dict[str, Any]]:
        ssl_context = await self.hass.async_add_executor_job(build_ssl_context)
        session = aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(ssl=ssl_context)
        )
        try:
            api = CzTowngasApi(session)
            self._sysid = await api.query_sysid(code)
            response = await api.bind_users(self._sysid)
        finally:
            await session.close()
        accounts = response.get("custlist") or []
        return [acc for acc in accounts if acc.get("custid")]

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            code = extract_code(user_input[CONF_CODE])
            if not code:
                errors["base"] = "invalid_code"
            else:
                try:
                    self._accounts = await self._async_authenticate(code)
                except CzAuthError:
                    errors["base"] = "invalid_auth"
                except CzApiError:
                    errors["base"] = "cannot_connect"
                except Exception:  # noqa: BLE001
                    errors["base"] = "unknown"
                else:
                    if not self._accounts:
                        errors["base"] = "no_accounts"
                    elif len(self._accounts) == 1:
                        return await self._async_create(self._accounts[0])
                    else:
                        return await self.async_step_account()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_CODE): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.TEXT
                        )
                    )
                }
            ),
            description_placeholders={"oauth_url": OAUTH_URL},
            errors=errors,
        )

    async def async_step_account(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            account = next(
                (a for a in self._accounts if str(a["custid"]) == user_input[CONF_CUSTID]),
                None,
            )
            if account is not None:
                return await self._async_create(account)

        options = [
            selector.SelectOptionDict(value=str(a["custid"]), label=_account_label(a))
            for a in self._accounts
        ]
        return self.async_show_form(
            step_id="account",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_CUSTID): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=options,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    async def _async_create(self, account: dict[str, Any]) -> FlowResult:
        custid = str(account["custid"])
        await self.async_set_unique_id(custid)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=f"常州港华燃气 {custid[-4:]}",
            data={
                CONF_SYSID: self._sysid,
                CONF_CUSTID: custid,
                CONF_ACCOUNT_NAME: account.get("custname") or "",
                CONF_METER_NO: account.get("meterno") or "",
                CONF_ADDRESS: account.get("address") or "",
            },
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> FlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])

        if user_input is not None and entry is not None:
            code = extract_code(user_input[CONF_CODE])
            if not code:
                errors["base"] = "invalid_code"
            else:
                try:
                    accounts = await self._async_authenticate(code)
                except CzAuthError:
                    errors["base"] = "invalid_auth"
                except CzApiError:
                    errors["base"] = "cannot_connect"
                except Exception:  # noqa: BLE001
                    errors["base"] = "unknown"
                else:
                    if not accounts:
                        errors["base"] = "no_accounts"
                    else:
                        self.hass.config_entries.async_update_entry(
                            entry,
                            data={**entry.data, CONF_SYSID: self._sysid},
                        )
                        return self.async_abort(reason="reauth_successful")

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_CODE): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.TEXT
                        )
                    )
                }
            ),
            description_placeholders={"oauth_url": OAUTH_URL},
            errors=errors,
        )

    @staticmethod
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        return CzTowngasOptionsFlow()


class CzTowngasOptionsFlow(config_entries.OptionsFlow):
    """Options: polling interval."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current = self.config_entry.options.get(
            CONF_SCAN_INTERVAL_HOURS, DEFAULT_SCAN_INTERVAL_HOURS
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCAN_INTERVAL_HOURS, default=current
                    ): vol.All(
                        vol.Coerce(int),
                        vol.Range(
                            min=MIN_SCAN_INTERVAL_HOURS,
                            max=MAX_SCAN_INTERVAL_HOURS,
                        ),
                    )
                }
            ),
        )
