"""Sensors for the Changzhou Towngas integration."""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_CUSTID, CONF_METER_NO, DOMAIN
from .coordinator import CzTowngasCoordinator


def _num(value: Any) -> float | int | None:
    """The API mixes ints, numeric strings and '-' placeholders."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    return int(number) if number.is_integer() else number


def _latest(data: dict[str, Any]) -> dict[str, Any]:
    return data.get("latest") or {}


def _daily_item(data: dict[str, Any], day: dt.date) -> dict[str, Any]:
    target = day.isoformat()
    for item in reversed(data.get("daily") or []):
        if str(item.get("period")) == target:
            return item
    return {}


def _today_usage(data: dict[str, Any]) -> float | int | None:
    today = dt.date.fromisoformat(data["today"])
    return _num(_daily_item(data, today).get("volume"))


def _yesterday_usage(data: dict[str, Any]) -> float | int | None:
    today = dt.date.fromisoformat(data["today"])
    return _num(_daily_item(data, today - dt.timedelta(days=1)).get("volume"))


def _month_usage(data: dict[str, Any]) -> float | None:
    values = [_num(item.get("volume")) for item in (data.get("daily") or [])]
    numeric = [value for value in values if value is not None]
    if not numeric:
        return None
    return round(sum(numeric), 3)


def _meter_attrs(data: dict[str, Any]) -> dict[str, Any]:
    latest = _latest(data)
    return {
        "last_reading": latest.get("lastreading"),
        "last_reading_time": latest.get("lastreadingtime"),
        "current_reading_time": latest.get("currreadingtime"),
    }


def _bill_attrs(data: dict[str, Any]) -> dict[str, Any]:
    latest = _latest(data)
    return {
        "period": latest.get("period"),
        "paid": latest.get("paid"),
        "paid_state": latest.get("paidstate"),
        "history": [
            {
                "period": item.get("period"),
                "volume": item.get("volume"),
                "amount": item.get("amount"),
                "paid_state": item.get("paidstate"),
            }
            for item in (data.get("history") or [])
        ],
    }


def _balance_attrs(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "next_saving": data.get("next_saving"),
        "now_actual_pay": data.get("now_actual_pay"),
        "late_fee": data.get("late_fee"),
    }


def _today_attrs(data: dict[str, Any]) -> dict[str, Any]:
    today = dt.date.fromisoformat(data["today"])
    item = _daily_item(data, today)
    return {
        "date": data["today"],
        "max_temp": item.get("maxtemp"),
        "min_temp": item.get("mintemp"),
    }


def _step_attrs(data: dict[str, Any]) -> dict[str, Any]:
    step = data.get("step") or {}
    return {
        "annual_usage": step.get("gasamount"),
        "remark": step.get("remark"),
        "tiers": step.get("stepgaslist") or [],
    }


@dataclass(frozen=True, kw_only=True)
class CzSensorDef:
    key: str
    value_fn: Callable[[dict[str, Any]], Any]
    unit: str | None = None
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None
    icon: str | None = None
    attrs_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None


SENSORS: tuple[CzSensorDef, ...] = (
    CzSensorDef(
        key="meter_reading",
        value_fn=lambda d: _num(_latest(d).get("currreading")),
        unit=UnitOfVolume.CUBIC_METERS,
        device_class=SensorDeviceClass.GAS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:meter-gas",
        attrs_fn=_meter_attrs,
    ),
    CzSensorDef(
        key="period_volume",
        value_fn=lambda d: _num(_latest(d).get("volume")),
        unit=UnitOfVolume.CUBIC_METERS,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fire",
    ),
    CzSensorDef(
        key="period_amount",
        value_fn=lambda d: _num(_latest(d).get("amount")),
        unit="CNY",
        device_class=SensorDeviceClass.MONETARY,
        icon="mdi:cash",
        attrs_fn=_bill_attrs,
    ),
    CzSensorDef(
        key="balance",
        value_fn=lambda d: _num(d.get("balance")),
        unit="CNY",
        device_class=SensorDeviceClass.MONETARY,
        icon="mdi:wallet",
        attrs_fn=_balance_attrs,
    ),
    CzSensorDef(
        key="arrears",
        value_fn=lambda d: _num(d.get("arrears")),
        unit="CNY",
        device_class=SensorDeviceClass.MONETARY,
        icon="mdi:cash-alert",
    ),
    CzSensorDef(
        key="today_usage",
        value_fn=_today_usage,
        unit=UnitOfVolume.CUBIC_METERS,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:calendar-today",
        attrs_fn=_today_attrs,
    ),
    CzSensorDef(
        key="yesterday_usage",
        value_fn=_yesterday_usage,
        unit=UnitOfVolume.CUBIC_METERS,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:calendar-arrow-left",
    ),
    CzSensorDef(
        key="month_usage",
        value_fn=_month_usage,
        unit=UnitOfVolume.CUBIC_METERS,
        state_class=SensorStateClass.TOTAL,
        icon="mdi:calendar-month",
    ),
    CzSensorDef(
        key="year_usage",
        value_fn=lambda d: _num(d.get("year_volume")),
        unit=UnitOfVolume.CUBIC_METERS,
        device_class=SensorDeviceClass.GAS,
        state_class=SensorStateClass.TOTAL,
        icon="mdi:calendar-range",
    ),
    CzSensorDef(
        key="step",
        value_fn=lambda d: (d.get("step") or {}).get("stepname"),
        icon="mdi:stairs",
        attrs_fn=_step_attrs,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: CzTowngasCoordinator = entry.runtime_data
    async_add_entities(
        CzTowngasSensor(coordinator, entry, definition) for definition in SENSORS
    )


class CzTowngasSensor(CoordinatorEntity[CzTowngasCoordinator], SensorEntity):
    """One measurement from the gas account."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: CzTowngasCoordinator,
        entry: ConfigEntry,
        definition: CzSensorDef,
    ) -> None:
        super().__init__(coordinator)
        self._definition = definition
        custid = entry.data[CONF_CUSTID]
        self._attr_unique_id = f"{custid}_{definition.key}"
        self._attr_translation_key = definition.key
        self._attr_native_unit_of_measurement = definition.unit
        self._attr_device_class = definition.device_class
        self._attr_state_class = definition.state_class
        self._attr_icon = definition.icon
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, custid)},
            name=f"常州港华燃气 {custid[-4:]}",
            manufacturer="常州港华燃气",
            model="燃气表",
            serial_number=entry.data.get(CONF_METER_NO),
        )

    @property
    def suggested_object_id(self) -> str:
        """Keep entity IDs ASCII regardless of the localized entity name."""
        return f"cz_gas_{self._definition.key}"

    @property
    def native_value(self) -> Any:
        return self._definition.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self._definition.attrs_fn is None:
            return None
        return self._definition.attrs_fn(self.coordinator.data)
