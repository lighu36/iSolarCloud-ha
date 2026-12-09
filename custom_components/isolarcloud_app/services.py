"""Services for iSolarCloud (App)."""

from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv

from .api import ISolarCloudError
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

SERVICE_SET_PARAM = "set_param"
SERVICE_SELF_CHECK = "start_self_check"
SERVICE_REFRESH = "refresh"

SET_PARAM_SCHEMA = vol.Schema(
    {
        vol.Required("ps_key"): cv.string,
        vol.Required("params"): vol.All(
            cv.ensure_list,
            [
                vol.Schema(
                    {
                        vol.Required("point_id"): cv.string,
                        vol.Required("value"): vol.Coerce(str),
                    }
                )
            ],
        ),
    }
)

SELF_CHECK_SCHEMA = vol.Schema({vol.Required("ps_key"): cv.string})
REFRESH_SCHEMA = vol.Schema({})


async def async_register_services(hass: HomeAssistant, entry) -> None:
    """注册服务（每个 config entry 只注册一次）。"""
    if hass.services.has_service(DOMAIN, SERVICE_REFRESH):
        return

    coordinator = entry.runtime_data.coordinator
    client = entry.runtime_data.client

    async def _refresh(call: ServiceCall) -> None:
        await coordinator.async_request_refresh()

    async def _set_param(call: ServiceCall) -> None:
        ps_key = call.data["ps_key"]
        params = call.data["params"]
        _LOGGER.info("设置参数 ps_key=%s %s", ps_key, params)
        try:
            await client.check_remote_control(ps_key)
            await client.set_param(ps_key, params)
        except ISolarCloudError as err:
            _LOGGER.error("参数设置失败: %s", err)
            raise

    async def _self_check(call: ServiceCall) -> None:
        try:
            await client.start_self_check(call.data["ps_key"])
        except ISolarCloudError as err:
            _LOGGER.error("自检启动失败: %s", err)
            raise

    hass.services.async_register(
        DOMAIN, SERVICE_REFRESH, _refresh, schema=REFRESH_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SET_PARAM, _set_param, schema=SET_PARAM_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SELF_CHECK, _self_check, schema=SELF_CHECK_SCHEMA
    )
