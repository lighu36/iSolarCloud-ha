"""Sensor platform for iSolarCloud (App)."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfEnergy, UnitOfPower, UnitOfReactivePower
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import ISolarCloudAppEntry
from .const import (
    DEVICE_POINT_DEFS,
    DEVICE_STATUS,
    DEVICE_TEXT_POINTS,
    DEVICE_TYPES,
    DOMAIN,
    PLANT_POINT_DEFS,
    SCALAR_DEFS,
)
from .coordinator import ISolarCloudCoordinator
from .util import (
    capability_ok,
    curve_values,
    device_points_map,
    scalar_value,
    virgin_value,
)

_LOGGER = logging.getLogger(__name__)

DEV_CLASS = {
    "energy": SensorDeviceClass.ENERGY,
    "power": SensorDeviceClass.POWER,
    "reactive_power": SensorDeviceClass.REACTIVE_POWER,
    "battery": SensorDeviceClass.BATTERY,
    "monetary": SensorDeviceClass.MONETARY,
    "weight": SensorDeviceClass.WEIGHT,
    "temperature": SensorDeviceClass.TEMPERATURE,
    "voltage": SensorDeviceClass.VOLTAGE,
    "current": SensorDeviceClass.CURRENT,
    "frequency": SensorDeviceClass.FREQUENCY,
    "power_factor": SensorDeviceClass.POWER_FACTOR,
    "duration": SensorDeviceClass.DURATION,
}

STATE_CLASS = {
    "measurement": SensorStateClass.MEASUREMENT,
    "total_increasing": SensorStateClass.TOTAL_INCREASING,
    "total": SensorStateClass.TOTAL,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ISolarCloudAppEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data.coordinator
    entities: list[SensorEntity] = []

    def add(entity) -> None:
        """安全加入实体：单个失败只记日志，不影响整个平台。"""
        if entity is not None:
            entities.append(entity)

    plants = coordinator.data.get("plants") or {}
    for ps_id, plant in plants.items():
        ps_name = coordinator.plant_names.get(ps_id, f"电站 {ps_id}")
        caps = plant.get("capabilities") or {}
        device = DeviceInfo(
            identifiers={(DOMAIN, ps_id)},
            name=ps_name,
            manufacturer="Sungrow",
            model="iSolarCloud 电站",
        )

        # ---- 电站点位实体（按能力过滤，无能力的点位不创建）----
        for point, (name, dev_class, state_class, scale, unit, need) in PLANT_POINT_DEFS.items():
            if not capability_ok(caps, need):
                continue
            add(_safe_make(
                ISolarCloudPointSensor,
                coordinator, device, ps_id, point, name, dev_class, state_class, scale, unit,
            ))

        # ---- 标量实体 ----
        for field, (name, dev_class, state_class, scale, unit) in SCALAR_DEFS.items():
            add(_safe_make(
                ISolarCloudScalarSensor,
                coordinator, device, ps_id, field, name, dev_class, state_class, scale, unit,
            ))

        # ---- 电站汇总状态 ----
        add(_safe_make(ISolarCloudPlantStatusSensor, coordinator, device, ps_id))

        # ---- 设备 ----
        for dev in (coordinator.data.get("devices") or {}).get(ps_id, []):
            dev_id = str(dev.get("uuid") or dev.get("dev_id") or "")
            if not dev_id:
                continue
            dev_type = str(dev.get("device_type") or "")
            sn = dev.get("device_pro_sn") or dev.get("device_sn") or dev_id
            dev_name = (
                dev.get("device_name")
                or dev.get("dev_name")
                or f"{DEVICE_TYPES.get(dev_type, '设备')} {sn}"
            )
            dev_info = DeviceInfo(
                identifiers={(DOMAIN, f"{ps_id}_{dev_id}")},
                name=dev_name,
                manufacturer="Sungrow",
                model=dev.get("device_model") or dev.get("type_name")
                or DEVICE_TYPES.get(dev_type, f"type {dev_type}"),
                serial_number=str(sn),
                via_device=(DOMAIN, ps_id),
            )
            add(_safe_make(ISolarCloudDeviceSensor, coordinator, dev_info, ps_id, dev_id, dev))

            # 设备实时点位
            ps_key = dev.get("ps_key")
            if not ps_key:
                continue
            for pid, (name, dev_class, state_class, scale, unit) in DEVICE_POINT_DEFS.items():
                add(_safe_make(
                    ISolarCloudDevicePointSensor,
                    coordinator, dev_info, ps_id, dev_id, ps_key,
                    pid, name, dev_class, state_class, scale, unit,
                ))
            for pid, name in DEVICE_TEXT_POINTS.items():
                add(_safe_make(
                    ISolarCloudDeviceTextSensor,
                    coordinator, dev_info, ps_id, dev_id, ps_key, pid, name,
                ))

    _LOGGER.info("iSolarCloud: 创建 %d 个实体", len(entities))
    async_add_entities(entities)


def _safe_make(factory, *args, **kwargs):
    """构造单个实体，失败只记日志，不影响整个平台。"""
    try:
        return factory(*args, **kwargs)
    except Exception:  # noqa: BLE001 - 单个实体失败不应拖垮整个平台
        _LOGGER.exception("创建 %s 失败，已跳过", getattr(factory, "__name__", factory))
        return None


def _scaled(val: float | None, scale: float) -> float | None:
    if val is None:
        return None
    return round(val * scale, 4)


class _PlantBase(CoordinatorEntity[ISolarCloudCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, device, ps_id, key, name, unit, state_class, dev_class=None):
        super().__init__(coordinator)
        self._ps_id = ps_id
        self._key = key
        self._attr_device_info = device
        self._attr_name = name
        if unit:
            self._attr_native_unit_of_measurement = unit
        if state_class and state_class in STATE_CLASS:
            self._attr_state_class = STATE_CLASS[state_class]
        if dev_class and dev_class in DEV_CLASS:
            self._attr_device_class = DEV_CLASS[dev_class]
        self._attr_available = False
        self._sync()

    def _plant(self) -> dict:
        return (self.coordinator.data.get("plants") or {}).get(self._ps_id) or {}

    def _compute(self) -> float | None:
        raise NotImplementedError

    def _sync(self) -> None:
        val = self._compute()
        if val is None:
            self._attr_native_value = None
            self._attr_available = False
        else:
            self._attr_available = True
            self._attr_native_value = val

    @callback
    def _handle_coordinator_update(self) -> None:
        self._sync()
        self.async_write_ha_state()


class ISolarCloudPointSensor(_PlantBase):
    """pXXXXX 点位（自动换算单位）。"""

    def __init__(self, coordinator, device, ps_id, point, name, dev_class, state_class, scale, unit):
        self._point = point
        self._scale = scale
        super().__init__(coordinator, device, ps_id, point, name, unit, state_class, dev_class)
        self._attr_unique_id = f"{ps_id}_p{point}"

    def _compute(self) -> float | None:
        return _scaled(virgin_value(self._plant().get("detail") or {}, self._point), self._scale)

    def _sync(self) -> None:
        super()._sync()
        # 当前功率额外挂上今日功率曲线，方便前端画图
        if self._point == "83033":
            curve = self._plant().get("curve") or {}
            values = curve_values(curve)
            stamps = curve.get("timestamps") or []
            if values:
                self._attr_extra_state_attributes = {
                    "curve_timestamps": stamps,
                    "curve_values_w": values,
                    "peak_today_w": max(values),
                }


class ISolarCloudScalarSensor(_PlantBase):
    """详情标量字段。"""

    def __init__(self, coordinator, device, ps_id, field, name, dev_class, state_class, scale, unit):
        self._field = field
        self._scale = scale
        super().__init__(coordinator, device, ps_id, field, name, unit, state_class, dev_class)
        self._attr_unique_id = f"{ps_id}_{field}"

    def _compute(self) -> float | None:
        return _scaled(scalar_value(self._plant().get("detail") or {}, self._field), self._scale)


class ISolarCloudPlantStatusSensor(CoordinatorEntity[ISolarCloudCoordinator], SensorEntity):
    """电站运行状态（文字 + 属性）。"""

    _attr_has_entity_name = True
    _attr_name = "电站状态"
    _attr_icon = "mdi:solar-power-variant"

    def __init__(self, coordinator, device, ps_id):
        super().__init__(coordinator)
        self._ps_id = ps_id
        self._attr_device_info = device
        self._attr_unique_id = f"{ps_id}_plant_status"
        self._sync()

    def _sync(self) -> None:
        plant = (self.coordinator.data.get("plants") or {}).get(self._ps_id) or {}
        detail = plant.get("detail") or {}
        caps = plant.get("capabilities") or {}
        status_count = self.coordinator.data.get("status_count") or {}

        fault = str(detail.get("ps_fault_status") or "")
        offline = str(status_count.get("offline_count") or "0")

        if fault == "1":
            state = "故障"
        elif fault == "2":
            state = "告警"
        elif offline not in ("0", ""):
            state = "离线"
        else:
            state = "正常"
        self._attr_native_value = state

        capacity = detail.get("design_capacity")
        if isinstance(capacity, dict):
            capacity = capacity.get("value")

        self._attr_extra_state_attributes = {
            "ps_id": self._ps_id,
            "装机容量": capacity,
            "运行天数": detail.get("run_days"),
            "安装日期": detail.get("install_date"),
            "纬度": detail.get("latitude"),
            "经度": detail.get("longitude"),
            "逆变器型号": detail.get("device_model"),
            "在线设备数": status_count.get("normal_count"),
            "离线设备数": status_count.get("offline_count"),
            "未读告警": self.coordinator.data.get("fault_unread"),
            "未读消息": self.coordinator.data.get("msg_count"),
            "有电表": caps.get("ammeter", False),
            "有储能": bool(caps.get("pcs") or caps.get("battery")),
        }

    @callback
    def _handle_coordinator_update(self) -> None:
        self._sync()
        self.async_write_ha_state()


class ISolarCloudDeviceSensor(CoordinatorEntity[ISolarCloudCoordinator], SensorEntity):
    """设备在线状态。"""

    _attr_has_entity_name = True
    _attr_name = "状态"
    _attr_icon = "mdi:state-machine"

    def __init__(self, coordinator, device, ps_id, dev_id, raw):
        super().__init__(coordinator)
        self._ps_id = ps_id
        self._dev_id = dev_id
        self._raw = raw
        self._attr_device_info = device
        self._attr_unique_id = f"{ps_id}_{dev_id}_status"
        self._sync()

    def _sync(self) -> None:
        for d in (self.coordinator.data.get("devices") or {}).get(self._ps_id, []):
            if str(d.get("uuid") or d.get("dev_id") or "") == self._dev_id:
                self._raw = d
                break
        status = str(self._raw.get("device_status") or "")
        self._attr_native_value = DEVICE_STATUS.get(status, status or "未知")
        self._attr_extra_state_attributes = {
            "设备类型": self._raw.get("type_name"),
            "设备SN": self._raw.get("device_pro_sn") or self._raw.get("device_sn"),
            "型号": self._raw.get("device_model"),
            "故障状态": self._raw.get("dev_fault_status"),
            "ps_key": self._raw.get("ps_key"),
            "UUID": self._dev_id,
        }

    @callback
    def _handle_coordinator_update(self) -> None:
        self._sync()
        self.async_write_ha_state()


class _DevicePointBase(CoordinatorEntity[ISolarCloudCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, device, ps_id, dev_id, ps_key, pid, name, unit, state_class, dev_class=None):
        super().__init__(coordinator)
        self._ps_id = ps_id
        self._dev_id = dev_id
        self._ps_key = ps_key
        self._pid = pid
        self._attr_device_info = device
        self._attr_name = name
        self._attr_unique_id = f"{ps_id}_{dev_id}_p{pid}"
        if unit:
            self._attr_native_unit_of_measurement = unit
        if state_class and state_class in STATE_CLASS:
            self._attr_state_class = STATE_CLASS[state_class]
        if dev_class and dev_class in DEV_CLASS:
            self._attr_device_class = DEV_CLASS[dev_class]
        self._attr_available = False
        self._sync()

    def _points(self) -> dict:
        return (self.coordinator.data.get("device_points") or {}).get(self._ps_key) or {}

    def _sync(self) -> None:
        raise NotImplementedError

    @callback
    def _handle_coordinator_update(self) -> None:
        self._sync()
        self.async_write_ha_state()


class ISolarCloudDevicePointSensor(_DevicePointBase):
    """逆变器等设备的实时数值点位。"""

    def __init__(self, coordinator, device, ps_id, dev_id, ps_key, pid, name, dev_class, state_class, scale, unit):
        self._scale = scale
        super().__init__(
            coordinator, device, ps_id, dev_id, ps_key, pid, name, unit, state_class, dev_class
        )

    def _sync(self) -> None:
        numeric, _ = device_points_map(self._points())
        val = numeric.get(self._pid)
        if val is None:
            self._attr_native_value = None
            self._attr_available = False
        else:
            self._attr_native_value = _scaled(val, self._scale)
            self._attr_available = True


class ISolarCloudDeviceTextSensor(_DevicePointBase):
    """设备文本点位（如运行状态）。"""

    def __init__(self, coordinator, device, ps_id, dev_id, ps_key, pid, name):
        super().__init__(
            coordinator, device, ps_id, dev_id, ps_key, pid, name, None, None
        )

    def _sync(self) -> None:
        _, text = device_points_map(self._points())
        val = text.get(self._pid)
        if val is None:
            self._attr_native_value = None
            self._attr_available = False
        else:
            self._attr_native_value = val
            self._attr_available = True
