"""Async client for the Changzhou Towngas WeChat H5 backend."""

from __future__ import annotations

import json
import ssl
from pathlib import Path
from typing import Any

import aiohttp
import certifi

from .const import (
    API_URL,
    SERVICE_ARREARS,
    SERVICE_BILL_DETAIL,
    SERVICE_BILL_LIST,
    SERVICE_BIND_USER,
    SERVICE_DAILY_GAS,
    SERVICE_STEP_GAS,
    SERVICE_SYSID,
)

_INTERMEDIATE_PEM = Path(__file__).with_name("digicert_intermediate.pem")


class CzApiError(Exception):
    """Generic API error."""


class CzAuthError(CzApiError):
    """The sysid is missing, expired or invalid."""


def build_ssl_context() -> ssl.SSLContext:
    """Return a verified TLS context that also trusts the missing intermediate.

    The backend sends only its leaf certificate and omits the DigiCert
    intermediate, so stock trust stores fail with "unable to get local issuer
    certificate". We keep verification on and add the public intermediate.
    """
    context = ssl.create_default_context(cafile=certifi.where())
    context.load_verify_locations(cadata=_INTERMEDIATE_PEM.read_text(encoding="ascii"))
    return context


class CzTowngasApi:
    """Thin wrapper around POST /dbg/post?service=..."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def close(self) -> None:
        await self._session.close()

    async def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        timeout = aiohttp.ClientTimeout(total=30)
        try:
            async with self._session.post(API_URL, json=payload, timeout=timeout) as resp:
                text = await resp.text()
                if resp.status != 200:
                    raise CzApiError(f"HTTP {resp.status}")
        except aiohttp.ClientError as err:
            raise CzApiError(str(err)) from err

        try:
            data = json.loads(text)
        except ValueError as err:
            raise CzApiError("接口返回的不是合法 JSON") from err

        code = data.get("code", data.get("errcode"))
        message = data.get("message") or data.get("errmsg") or ""

        if code in (0, None):
            return data

        if code in (-1, 1003, 1004) or any(
            word in message for word in ("会话过期", "登录过期", "sysid无效")
        ):
            raise CzAuthError(message or "登录态已过期")

        raise CzApiError(message or f"接口错误 code={code}")

    async def query_sysid(self, code: str) -> str:
        """Exchange a WeChat OAuth code for a session id."""
        data = await self._post(
            {"service": SERVICE_SYSID, "source": "mpwechat", "code": code}
        )
        sysid = data.get("sysid")
        if not sysid:
            raise CzAuthError(data.get("message") or "未获取到 sysid")
        return sysid

    async def bind_users(self, sysid: str) -> dict[str, Any]:
        return await self._post({"service": SERVICE_BIND_USER, "sysid": sysid})

    async def bill_list(
        self, sysid: str, custid: str, year: int | str | None = None
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "service": SERVICE_BILL_LIST,
            "sysid": sysid,
            "custid": custid,
        }
        if year is not None:
            payload["year"] = str(year)
        return await self._post(payload)

    async def bill_detail(
        self,
        sysid: str,
        custid: str,
        last_reading_time: str,
        curr_reading_time: str,
    ) -> dict[str, Any]:
        return await self._post(
            {
                "service": SERVICE_BILL_DETAIL,
                "sysid": sysid,
                "custid": custid,
                "lastreadingtime": last_reading_time,
                "currreadingtime": curr_reading_time,
            }
        )

    async def daily_gas(self, sysid: str, custid: str, date: str) -> dict[str, Any]:
        return await self._post(
            {
                "service": SERVICE_DAILY_GAS,
                "sysid": sysid,
                "custid": custid,
                "date": date,
            }
        )

    async def step_gas(self, sysid: str, custid: str) -> dict[str, Any]:
        return await self._post(
            {"service": SERVICE_STEP_GAS, "sysid": sysid, "custid": custid}
        )

    async def arrears(self, sysid: str, custid: str) -> dict[str, Any]:
        return await self._post(
            {
                "service": SERVICE_ARREARS,
                "sysid": sysid,
                "custid": custid,
                "isdetail": False,
            }
        )
