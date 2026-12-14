"""The Changzhou Towngas (常州港华燃气) integration."""

from __future__ import annotations

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady

from .api import CzApiError, CzAuthError, CzTowngasApi, build_ssl_context
from .const import CONF_CUSTID, CONF_SYSID
from .coordinator import CzTowngasCoordinator

PLATFORMS: list[Platform] = [Platform.SENSOR]

CzConfigEntry = ConfigEntry[CzTowngasCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: CzConfigEntry) -> bool:
    ssl_context = await hass.async_add_executor_job(build_ssl_context)
    session = aiohttp.ClientSession(
        connector=aiohttp.TCPConnector(ssl=ssl_context)
    )
    api = CzTowngasApi(session)
    coordinator = CzTowngasCoordinator(
        hass,
        entry,
        api,
        entry.data[CONF_SYSID],
        entry.data[CONF_CUSTID],
    )

    try:
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryAuthFailed:
        await api.close()
        raise
    except Exception as err:  # noqa: BLE001
        await api.close()
        if isinstance(err, (CzApiError, CzAuthError)):
            raise ConfigEntryNotReady(str(err)) from err
        raise

    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: CzConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.api.close()
    return unloaded


async def _async_reload_entry(hass: HomeAssistant, entry: CzConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
