"""离线实体构造测试：用 HA 桩模块实例化所有实体，验证无异常。

用法：
    python test_entities_offline.py

不需要 homeassistant 包，全部用最小桩替换。
"""

from __future__ import annotations

import asyncio
import importlib.util
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).parent
PKG = ROOT / "custom_components" / "isolarcloud_app"


# ---------------- HA 桩 ----------------

def _mod(name: str, **attrs) -> types.ModuleType:
    m = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(m, k, v)
    sys.modules[name] = m
    return m


class _Enum:
    def __init__(self, value):
        self.value = value

    def __repr__(self):
        return f"<{self.value}>"


class _SensorDeviceClass:
    ENERGY = _Enum("energy")
    POWER = _Enum("power")
    REACTIVE_POWER = _Enum("reactive_power")
    BATTERY = _Enum("battery")
    MONETARY = _Enum("monetary")
    WEIGHT = _Enum("weight")
    TEMPERATURE = _Enum("temperature")
    VOLTAGE = _Enum("voltage")
    CURRENT = _Enum("current")
    FREQUENCY = _Enum("frequency")
    POWER_FACTOR = _Enum("power_factor")
    DURATION = _Enum("duration")


class _SensorStateClass:
    MEASUREMENT = _Enum("measurement")
    TOTAL_INCREASING = _Enum("total_increasing")
    TOTAL = _Enum("total")


class _BinarySensorDeviceClass:
    PROBLEM = _Enum("problem")
    CONNECTIVITY = _Enum("connectivity")


class _Entity:
    """模拟 HomeAssistant Entity：强制校验关键属性。"""

    _attr_has_entity_name = False
    _attr_name = None
    _attr_unique_id = None
    _attr_device_info = None
    _attr_available = True
    _attr_native_value = None
    _attr_native_unit_of_measurement = None
    _attr_state_class = None
    _attr_device_class = None
    _attr_extra_state_attributes = None

    def __init__(self):
        self.hass = None
        self.entity_id = None

    def async_write_ha_state(self):
        # 关键校验：unique_id 必须存在，否则 HA 会报错
        if not self._attr_unique_id:
            raise ValueError(f"{type(self).__name__} 缺少 unique_id")
        if not self._attr_name:
            raise ValueError(f"{type(self).__name__} 缺少 name")


class _SensorEntity(_Entity):
    pass


class _BinarySensorEntity(_Entity):
    _attr_is_on = None


class _Generic:
    """可下标基类桩，支持 Foo[Bar] 语法。"""

    def __class_getitem__(cls, item):
        return cls


class _DataUpdateCoordinator(_Generic):
    def __init__(self, *a, **kw):
        pass


class _CoordinatorEntity(_Generic):
    def __init__(self, coordinator):
        self.coordinator = coordinator

    @property
    def available(self):
        return getattr(self, "_attr_available", True)


class _Callback:
    def __call__(self, fn):
        return fn


_mod("homeassistant")
_mod("homeassistant.core", HomeAssistant=object, callback=_Callback())
_mod(
    "homeassistant.components",
)
_mod(
    "homeassistant.components.sensor",
    SensorDeviceClass=_SensorDeviceClass,
    SensorStateClass=_SensorStateClass,
    SensorEntity=_SensorEntity,
)
_mod(
    "homeassistant.components.binary_sensor",
    BinarySensorDeviceClass=_BinarySensorDeviceClass,
    BinarySensorEntity=_BinarySensorEntity,
)
_mod(
    "homeassistant.const",
    PERCENTAGE="%",
    UnitOfEnergy=types.SimpleNamespace(KILO_WATT_HOUR="kWh"),
    UnitOfPower=types.SimpleNamespace(KILO_WATT="kW"),
    UnitOfReactivePower=types.SimpleNamespace(KILO_VOLT_AMPERE_REACTIVE="kvar"),
    Platform=types.SimpleNamespace(SENSOR="sensor", BINARY_SENSOR="binary_sensor"),
)
_mod("homeassistant.helpers")
_mod("homeassistant.helpers.device_registry", DeviceInfo=dict)
_mod("homeassistant.helpers.entity_platform", AddEntitiesCallback=object)
_mod(
    "homeassistant.helpers.update_coordinator",
    CoordinatorEntity=_CoordinatorEntity,
    DataUpdateCoordinator=_DataUpdateCoordinator,
    UpdateFailed=Exception,
)
_mod("homeassistant.config_entries", ConfigEntry=object)
_mod("homeassistant.exceptions", ConfigEntryError=Exception)
_mod("homeassistant.helpers.aiohttp_client", async_get_clientsession=lambda h: None)


# ---------------- 加载集成模块 ----------------

pkg = types.ModuleType("isc")
pkg.__path__ = [str(PKG)]
sys.modules["isc"] = pkg


class _RuntimeData:
    def __init__(self, coordinator):
        self.coordinator = coordinator


# 先造 __init__ 需要的 ISolarCloudAppEntry 类型别名
init_src = (PKG / "__init__.py").read_text(encoding="utf-8")
init_src = init_src.replace("type ISolarCloudAppEntry = ConfigEntry[RuntimeData]", "")
init_src = init_src.replace("from homeassistant.const import Platform", "")
init_src = init_src.replace(
    "from .api import ISolarCloudClient\nfrom .coordinator import ISolarCloudCoordinator",
    "",
)
init_mod = types.ModuleType("isc.__init__")
init_mod.ISolarCloudAppEntry = object
sys.modules["isc"].ISolarCloudAppEntry = object
sys.modules["isc.__init__"] = init_mod

for name in ("const", "util", "api", "coordinator"):
    spec = importlib.util.spec_from_file_location(f"isc.{name}", PKG / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"isc.{name}"] = mod
    spec.loader.exec_module(mod)

# sensor / binary_sensor 依赖 `from . import ISolarCloudAppEntry`
sys.modules["isc"].ISolarCloudAppEntry = object
for name in ("sensor", "binary_sensor"):
    spec = importlib.util.spec_from_file_location(f"isc.{name}", PKG / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"isc.{name}"] = mod
    spec.loader.exec_module(mod)

const = sys.modules["isc.const"]
util = sys.modules["isc.util"]
sensor_mod = sys.modules["isc.sensor"]
binary_mod = sys.modules["isc.binary_sensor"]


# ---------------- 构造假数据 ----------------

class FakeCoordinator:
    def __init__(self, data, names):
        self.data = data
        self.plant_names = names


def build_data(caps, with_curve=True):
    detail = {
        "p83022_map_virgin": {"value": "300", "unit": "Wh"},
        "p83024_map_virgin": {"value": "13231600", "unit": "Wh"},
        "p83033_map_virgin": {"value": "576", "unit": "W"},
        "p83202_map_virgin": {"value": "13750", "unit": "Wp"},
        "equivalent_hour": 0.03,
        "month_energy": 128.4,
        "month_income": 50.165,
        "total_energy": 1.323,
        "co2_reduce_total": 13.192,
        "coal_reduce_total": 5.346,
        "meter_reduce_total": 115057.0,
        "design_capacity": {"value": "13.75", "unit": "kWp"},
        "run_days": 344,
        "ps_fault_status": "3",
        "install_date": "2025-12-30 20:38:27",
        "latitude": 32.31,
        "longitude": 118.80,
        "device_model": "SG15T-CN",
        "has_ammeter": 0,
        "is_have_pcs": 0,
        "design_capacity_battery": {"value": "0", "unit": "度"},
        "is_have_es_inverter": 0,
    }
    curve = {}
    if with_curve:
        curve = {
            "timestamps": ["20261209070000", "20261209071500"],
            "curves": [{"key": "pv_power", "values": ["115", "576"]}],
        }
    devices = [
        {
            "uuid": "10000001",
            "ps_key": "1234567_1_1_1",
            "device_type": 1,
            "type_name": "逆变器",
            "device_pro_sn": "SN0000000001",
            "device_model": "SG15T-CN",
            "device_status": 1,
            "dev_fault_status": "3",
        },
        {
            "uuid": "10000002",
            "ps_key": "1234567_22_247_1",
            "device_type": 22,
            "type_name": "通信模块",
            "device_pro_sn": "SN0000000002",
            "device_status": 1,
        },
    ]
    points = {
        "1234567_1_1_1": {
            "code": "1",
            "group_data_list": [
                {
                    "tiled_display_data": [
                        {"point_id": 24, "value": "576", "unit": "W"},
                        {"point_id": 29, "value": "并网运行", "unit": ""},
                        {"point_id": 2, "value": "13.232", "unit": "MWh"},
                    ]
                }
            ],
        }
    }
    return {
        "plants": {
            "1234567": {
                "detail": detail,
                "production": {},
                "curve": curve,
                "capabilities": util.detect_capabilities(detail),
            }
        },
        "devices": {"1234567": devices},
        "device_points": points,
        "summary": {},
        "status_count": {"normal_count": 2, "offline_count": 0, "total_count": 2},
        "fault_unread": 0,
        "msg_count": 4,
    }


class FakeEntry:
    def __init__(self, coordinator):
        self.runtime_data = _RuntimeData(coordinator)


async def run_case(label, caps_override=None, with_curve=True):
    data = build_data(None, with_curve)
    if caps_override is not None:
        data["plants"]["1234567"]["capabilities"] = caps_override
    coord = FakeCoordinator(data, {"1234567": "测试电站"})
    entry = FakeEntry(coord)

    collected = []

    def add(entities, update_before_add=False):
        collected.extend(entities)

    await sensor_mod.async_setup_entry(None, entry, add)
    await binary_mod.async_setup_entry(None, entry, add)

    print(f"\n=== {label} ===")
    print(f"  实体总数: {len(collected)}")

    # 触发一次状态更新，验证 _sync 不炸
    errs = 0
    for e in collected:
        try:
            e.async_write_ha_state()
        except Exception as exc:  # noqa: BLE001
            errs += 1
            print(f"  [X] {type(e).__name__}: {exc}")
    print(f"  状态校验失败: {errs}")

    # 打印有值的实体
    valued = [e for e in collected if getattr(e, "_attr_native_value", None) is not None]
    print(f"  有值实体: {len(valued)}")
    for e in valued[:60]:
        unit = getattr(e, "_attr_native_unit_of_measurement", "") or ""
        print(f"     {e._attr_name:<16} = {e._attr_native_value} {unit}")
    return len(collected), errs


async def main():
    total_err = 0

    # 纯光伏并网（用户实际情况）
    n1, e1 = await run_case("纯光伏并网（无电表无储能）")
    total_err += e1

    # 有电表 + 储能
    n2, e2 = await run_case(
        "有电表 + 储能",
        caps_override={"ammeter": True, "pcs": True, "battery": True, "es_inverter": True},
    )
    total_err += e2

    # 无曲线数据
    n3, e3 = await run_case("无功率曲线", with_curve=False)
    total_err += e3

    print("\n" + "=" * 50)
    print(f"总计: 纯并网 {n1} 个 / 带储能 {n2} 个 / 无曲线 {n3} 个")
    print("结果:", "全部通过 ✅" if total_err == 0 else f"失败 {total_err} 项 ❌")
    return 0 if total_err == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
