"""iSolarCloud App private API client（按真实响应校准）。"""

from __future__ import annotations

import asyncio
from datetime import date
import json
import logging
from typing import Any

import aiohttp

from .const import (
    APP_KEY,
    EP_DEV_CHECK_REMOTE,
    EP_DEV_LIST,
    EP_DEV_PARAM_ISSUE,
    EP_DEV_POINTS,
    EP_DEV_SELFCHECK,
    EP_DEV_TYPES,
    EP_FAULT_LIST,
    EP_FAULT_UNREAD,
    EP_LOGIN,
    EP_MSG_COUNT,
    EP_PS_CURVE,
    EP_PS_DETAIL,
    EP_PS_LIST,
    EP_PS_PRODUCTION,
    EP_PS_STATUS_COUNT,
    EP_PS_SUMMARY,
    EP_PS_WEATHER,
    SYS_CODE,
)

_LOGGER = logging.getLogger(__name__)

TIMEOUT = aiohttp.ClientTimeout(total=30)


class ISolarCloudError(Exception):
    """Base error."""


class ISolarCloudAuthError(ISolarCloudError):
    """认证失败。"""


class ISolarCloudApiError(ISolarCloudError):
    """业务错误。"""


class ISolarCloudClient:
    """iSolarCloud 移动端私有 API 客户端。"""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        username: str,
        password: str,
    ) -> None:
        self._session = session
        self._host = host.rstrip("/")
        self._username = username
        self._password = password
        self._token: str | None = None
        self._user_id: str | None = None

    @property
    def token(self) -> str | None:
        return self._token

    @property
    def user_id(self) -> str | None:
        return self._user_id

    # ---------------- 底层 ----------------

    def _base_body(self) -> dict[str, Any]:
        body: dict[str, Any] = {"appkey": APP_KEY, "sys_code": SYS_CODE}
        if self._token:
            body["token"] = self._token
        if self._user_id:
            body["user_id"] = self._user_id
        return body

    async def _post(
        self,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        auth: bool = True,
        retry: bool = True,
    ) -> Any:
        body = self._base_body()
        if payload:
            body.update(payload)

        try:
            async with self._session.post(
                self._host + path,
                json=body,
                timeout=TIMEOUT,
                headers={"Content-Type": "application/json"},
            ) as resp:
                raw = await resp.text()
                status = resp.status
        except aiohttp.ClientError as err:
            raise ISolarCloudError(f"网络错误 @ {path}: {err}") from err
        except asyncio.TimeoutError as err:
            raise ISolarCloudError(f"超时 @ {path}") from err

        if status == 404:
            raise ISolarCloudApiError(f"端点不存在: {path}")
        if status != 200:
            raise ISolarCloudApiError(f"HTTP {status} @ {path}: {raw[:200]}")

        try:
            data = json.loads(raw)
        except ValueError as err:
            raise ISolarCloudApiError(f"非 JSON @ {path}: {raw[:200]}") from err

        code = str(data.get("result_code", ""))
        msg = data.get("result_msg", "")

        if code == "1":
            return data.get("result_data")

        if code == "E00003":
            if auth and retry:
                _LOGGER.debug("token 失效，重新登录后重试 %s", path)
                await self.login()
                return await self._post(path, payload, auth=auth, retry=False)
            raise ISolarCloudAuthError(f"token 无效: {msg}")

        raise ISolarCloudApiError(f"{code} {msg} @ {path}")

    # ---------------- 登录 ----------------

    async def login(self) -> dict[str, Any]:
        body = {
            "appkey": APP_KEY,
            "sys_code": SYS_CODE,
            "user_account": self._username,
            "user_password": self._password,
        }
        try:
            async with self._session.post(
                self._host + EP_LOGIN,
                json=body,
                timeout=TIMEOUT,
                headers={"Content-Type": "application/json"},
            ) as resp:
                raw = await resp.text()
        except aiohttp.ClientError as err:
            raise ISolarCloudError(f"登录网络错误: {err}") from err
        except asyncio.TimeoutError as err:
            raise ISolarCloudError("登录超时") from err

        try:
            data = json.loads(raw)
        except ValueError as err:
            raise ISolarCloudError(f"登录响应非 JSON: {raw[:200]}") from err

        rd = data.get("result_data") or {}
        state = str(rd.get("login_state", ""))

        if state == "1":
            token = rd.get("token")
            if not token:
                raise ISolarCloudAuthError("登录成功但无 token")
            self._token = token
            self._user_id = str(rd.get("user_id") or token.split("_")[0])
            _LOGGER.debug("登录成功 user_id=%s", self._user_id)
            return rd
        if state == "2":
            raise ISolarCloudAuthError(f"账号已锁定: {rd.get('msg') or '请稍后重试'}")
        raise ISolarCloudAuthError(f"账号或密码错误 (login_state={state})")

    # ---------------- 电站 ----------------

    async def get_plants(self) -> list[dict]:
        """电站列表（getSimplestPsList 才返回数据）。"""
        rd = await self._post(EP_PS_LIST, {})
        if isinstance(rd, dict):
            return rd.get("pageList") or []
        return rd or []

    async def get_summary(self) -> dict:
        return await self._post(EP_PS_SUMMARY, {}) or {}

    async def get_status_count(self) -> dict:
        return await self._post(EP_PS_STATUS_COUNT, {}) or {}

    async def get_plant_detail(self, ps_id: str) -> dict:
        return await self._post(EP_PS_DETAIL, {"ps_id": ps_id}) or {}

    async def get_plant_production(self, ps_id: str, day: date | None = None) -> dict:
        d = day or date.today()
        return await self._post(
            EP_PS_PRODUCTION,
            {"ps_id": ps_id, "date_type": "1", "date_id": d.strftime("%Y%m%d")},
        ) or {}

    async def get_plant_curve(self, ps_id: str, day: date | None = None) -> dict:
        """电站功率曲线（参数是驼峰 dateType/dateId）。"""
        d = day or date.today()
        return await self._post(
            EP_PS_CURVE,
            {"psId": ps_id, "dateType": "1", "dateId": d.strftime("%Y%m%d")},
        ) or {}

    async def get_plant_weather(self, ps_id: str) -> dict:
        return await self._post(EP_PS_WEATHER, {"ps_id": ps_id}) or {}

    # ---------------- 设备 ----------------

    async def get_devices(self, ps_id: str) -> list[dict]:
        rd = await self._post(EP_DEV_LIST, {"ps_id": ps_id}) or {}
        if isinstance(rd, dict):
            return rd.get("pageList") or []
        return rd or []

    async def get_device_types(self, ps_id: str) -> list[dict]:
        try:
            rd = await self._post(EP_DEV_TYPES, {"ps_id": ps_id}) or {}
        except ISolarCloudApiError as err:
            _LOGGER.debug("设备类型列表不可用: %s", err)
            return []
        if isinstance(rd, dict):
            return rd.get("device_type_list") or []
        return []

    async def get_device_points(self, ps_key: str) -> dict:
        """设备实时点位。

        必须用设备列表里的 ps_key（形如 1234567_1_1_1），
        传 ps_id/dev_id 只会返回 {"code":"0"}。
        """
        try:
            rd = await self._post(EP_DEV_POINTS, {"ps_key": ps_key}) or {}
        except ISolarCloudApiError as err:
            _LOGGER.debug("设备点位不可用 %s: %s", ps_key, err)
            return {}
        if str(rd.get("code")) != "1":
            _LOGGER.debug("设备点位无数据 %s: %s", ps_key, rd)
            return {}
        return rd

    # ---------------- 告警 ----------------

    async def get_fault_unread(self, fault_type: str = "1") -> int:
        try:
            rd = await self._post(EP_FAULT_UNREAD, {"type": fault_type}) or {}
            return int(rd.get("count") or 0)
        except (ISolarCloudApiError, ValueError, TypeError):
            return 0

    async def get_fault_list(self, ps_id: str | None = None, size: int = 20) -> list[dict]:
        payload: dict[str, Any] = {"page": 1, "size": size}
        if ps_id:
            payload["ps_id"] = ps_id
        try:
            rd = await self._post(EP_FAULT_LIST, payload) or {}
        except ISolarCloudApiError as err:
            _LOGGER.debug("故障列表不可用: %s", err)
            return []
        if isinstance(rd, dict):
            return rd.get("list") or rd.get("pageList") or []
        return rd or []

    async def get_message_count(self) -> int:
        try:
            rd = await self._post(EP_MSG_COUNT, {}) or {}
            return int(rd.get("count") or 0)
        except (ISolarCloudApiError, ValueError, TypeError):
            return 0

    # ---------------- 控制 ----------------

    async def check_remote_control(self, ps_key: str) -> dict:
        return await self._post(EP_DEV_CHECK_REMOTE, {"ps_key": ps_key}) or {}

    async def set_param(self, ps_key: str, params: list[dict[str, str]]) -> Any:
        return await self._post(
            EP_DEV_PARAM_ISSUE,
            {"ps_key": ps_key, "param_list": params},
        )

    async def start_self_check(self, ps_key: str) -> Any:
        return await self._post(EP_DEV_SELFCHECK, {"ps_key": ps_key})
