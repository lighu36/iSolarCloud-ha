"""DataUpdateCoordinator for iSolarCloud (App)."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ISolarCloudAuthError, ISolarCloudClient, ISolarCloudError
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN
from .util import (
    capability_ok,
    curve_values,
    detect_capabilities,
    device_points_map,
    scalar_value,
    virgin_value,
)

__all__ = [
    "ISolarCloudCoordinator",
    "capability_ok",
    "curve_values",
    "detect_capabilities",
    "device_points_map",
    "scalar_value",
    "virgin_value",
]

_LOGGER = logging.getLogger(__name__)

# 并发上限，避免一次性打爆网关
MAX_CONCURRENCY = 4


class ISolarCloudCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """轮询所有电站及其设备。"""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: ISolarCloudClient,
        scan_interval: int = DEFAULT_SCAN_INTERVAL,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=scan_interval),
            always_update=False,
        )
        self.client = client
        self.plant_names: dict[str, str] = {}

    async def _async_setup(self) -> None:
        await self.client.login()
        plants = await self.client.get_plants()
        for ps in plants:
            ps_id = str(ps.get("psId") or ps.get("ps_id") or "")
            if ps_id:
                self.plant_names[ps_id] = (
                    ps.get("psName") or ps.get("ps_name") or f"电站 {ps_id}"
                )
        _LOGGER.info(
            "iSolarCloud: 发现 %d 个电站: %s", len(self.plant_names), self.plant_names
        )

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            async with asyncio.timeout(240):
                return await self._fetch()
        except ISolarCloudAuthError as err:
            raise UpdateFailed(f"认证失败: {err}") from err
        except ISolarCloudError as err:
            raise UpdateFailed(f"接口错误: {err}") from err
        except asyncio.TimeoutError as err:
            raise UpdateFailed("拉取超时") from err

    async def _fetch(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "plants": {},
            "devices": {},
            "device_points": {},
            "summary": {},
            "status_count": {},
            "fault_unread": 0,
            "msg_count": 0,
        }

        try:
            data["summary"] = await self.client.get_summary()
        except ISolarCloudError as err:
            _LOGGER.debug("汇总失败: %s", err)

        try:
            data["status_count"] = await self.client.get_status_count()
        except ISolarCloudError as err:
            _LOGGER.debug("状态统计失败: %s", err)

        data["fault_unread"] = await self.client.get_fault_unread()
        data["msg_count"] = await self.client.get_message_count()

        sem = asyncio.Semaphore(MAX_CONCURRENCY)

        async def guarded(coro):
            async with sem:
                try:
                    return await coro
                except ISolarCloudError as err:
                    _LOGGER.debug("子请求失败: %s", err)
                    return None

        for ps_id in self.plant_names:
            detail, production, curve, devices = await asyncio.gather(
                guarded(self.client.get_plant_detail(ps_id)),
                guarded(self.client.get_plant_production(ps_id)),
                guarded(self.client.get_plant_curve(ps_id)),
                guarded(self.client.get_devices(ps_id)),
            )

            detail = detail or {}
            data["plants"][ps_id] = {
                "detail": detail,
                "production": production or {},
                "curve": curve or {},
                "capabilities": detect_capabilities(detail),
            }
            devices = devices or []
            data["devices"][ps_id] = devices

            # 拉每个设备的实时点位（用 ps_key）
            tasks = []
            keys = []
            for dev in devices:
                ps_key = dev.get("ps_key")
                if ps_key:
                    keys.append(ps_key)
                    tasks.append(guarded(self.client.get_device_points(ps_key)))
            if tasks:
                results = await asyncio.gather(*tasks)
                for ps_key, res in zip(keys, results):
                    if res:
                        data["device_points"][ps_key] = res

        return data


