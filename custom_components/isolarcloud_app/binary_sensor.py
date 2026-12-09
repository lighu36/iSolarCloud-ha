"""Binary sensor platform for iSolarCloud (App)."""

from __future__ import annotations

import logging

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ISolarCloudCoordinator
from . import ISolarCloudAppEntry

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ISolarCloudAppEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data.coordinator
    entities: list[BinarySensorEntity] = []
    for ps_id in (coordinator.data.get("plants") or {}):
        device = DeviceInfo(
            identifiers={(DOMAIN, ps_id)},
            name=coordinator.plant_names.get(ps_id, f"电站 {ps_id}"),
            manufacturer="Sungrow",
            model="iSolarCloud 电站",
        )
        entities.append(ISolarCloudFaultSensor(coordinator, device, ps_id))
        entities.append(ISolarCloudOnlineSensor(coordinator, device, ps_id))
    async_add_entities(entities)


class ISolarCloudFaultSensor(CoordinatorEntity[ISolarCloudCoordinator], BinarySensorEntity):
    """有未处理故障时为 on。"""

    _attr_has_entity_name = True
    _attr_name = "故障告警"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator, device, ps_id):
        super().__init__(coordinator)
        self._ps_id = ps_id
        self._attr_device_info = device
        self._attr_unique_id = f"{ps_id}_fault"
        self._refresh()

    def _refresh(self) -> None:
        detail = (
            (self.coordinator.data.get("plants") or {}).get(self._ps_id) or {}
        ).get("detail") or {}
        fault = str(detail.get("ps_fault_status") or "")
        unread = int(self.coordinator.data.get("fault_unread") or 0)
        self._attr_is_on = fault in ("1", "2") or unread > 0
        self._attr_extra_state_attributes = {
            "ps_fault_status": fault,
            "未读告警数": unread,
        }

    @callback
    def _handle_coordinator_update(self) -> None:
        self._refresh()
        self.async_write_ha_state()


class ISolarCloudOnlineSensor(CoordinatorEntity[ISolarCloudCoordinator], BinarySensorEntity):
    """电站在线状态。"""

    _attr_has_entity_name = True
    _attr_name = "在线"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator, device, ps_id):
        super().__init__(coordinator)
        self._ps_id = ps_id
        self._attr_device_info = device
        self._attr_unique_id = f"{ps_id}_online"
        self._refresh()

    def _refresh(self) -> None:
        detail = (
            (self.coordinator.data.get("plants") or {}).get(self._ps_id) or {}
        ).get("detail") or {}
        # usage_status: 3 表示正常在用；结合离线数判断
        status_count = self.coordinator.data.get("status_count") or {}
        offline = int(status_count.get("offline_count") or 0)
        total = int(status_count.get("total_count") or 0)
        devices = (self.coordinator.data.get("devices") or {}).get(self._ps_id) or []
        dev_online = any(
            str(d.get("device_status")) in ("1", "2", "3", "5") for d in devices
        )
        self._attr_is_on = dev_online and not (offline > 0 and offline >= total)

    @callback
    def _handle_coordinator_update(self) -> None:
        self._refresh()
        self.async_write_ha_state()
