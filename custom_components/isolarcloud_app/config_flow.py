"""Config flow for iSolarCloud (App)."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import ISolarCloudAuthError, ISolarCloudClient, ISolarCloudError
from .const import (
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_SERVER,
    CONF_USERNAME,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SERVER,
    DOMAIN,
    SERVERS,
)

_LOGGER = logging.getLogger(__name__)


class ISolarCloudConfigFlow(ConfigFlow, domain=DOMAIN):
    """处理配置流程。"""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            session = async_get_clientsession(self.hass)
            client = ISolarCloudClient(
                session,
                SERVERS[user_input[CONF_SERVER]],
                user_input[CONF_USERNAME],
                user_input[CONF_PASSWORD],
            )
            try:
                info = await client.login()
            except ISolarCloudAuthError as err:
                _LOGGER.warning("iSolarCloud 认证失败: %s", err)
                errors["base"] = "invalid_auth"
            except (ISolarCloudError, aiohttp.ClientError) as err:
                _LOGGER.warning("iSolarCloud 连接失败: %s", err)
                errors["base"] = "cannot_connect"
            else:
                uid = str(info.get("user_id") or client.user_id or "")
                await self.async_set_unique_id(f"{user_input[CONF_SERVER]}_{uid}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"iSolarCloud ({user_input[CONF_SERVER]})",
                    data={
                        CONF_SERVER: user_input[CONF_SERVER],
                        CONF_USERNAME: user_input[CONF_USERNAME],
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SERVER, default=DEFAULT_SERVER): SelectSelector(
                        SelectSelectorConfig(
                            options=list(SERVERS),
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    vol.Required(CONF_USERNAME): str,
                    vol.Required(CONF_PASSWORD): str,
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        return ISolarCloudOptionsFlow(config_entry)


class ISolarCloudOptionsFlow(OptionsFlow):
    """选项：轮询间隔。"""

    def __init__(self, config_entry) -> None:
        self._entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        current = self._entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_SCAN_INTERVAL, default=current): NumberSelector(
                        NumberSelectorConfig(
                            min=60,
                            max=3600,
                            step=30,
                            mode=NumberSelectorMode.BOX,
                            unit_of_measurement="秒",
                        )
                    )
                }
            ),
        )
