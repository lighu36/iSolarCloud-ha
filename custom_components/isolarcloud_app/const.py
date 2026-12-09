"""Constants for the iSolarCloud (App private API) integration.

所有字段名、参数名与单位均基于真实接口响应校准
（实测机型：Sungrow SG15T-CN 逆变器，13.75 kWp 户用光伏电站）。
"""

DOMAIN = "isolarcloud_app"

# ---- 移动端私有 API 常量（逆向自 com.isolarcloud.manager V2.1.6）----
APP_KEY = "ANDROIDE13EC118BD7892FE7AB5A3F20"
SYS_CODE = "900"

SERVERS = {
    "China": "https://gateway.isolarcloud.com",
    "International": "https://gateway.isolarcloud.com.hk",
    "Europe": "https://gateway.isolarcloud.eu",
    "Australia": "https://augateway.isolarcloud.com",
    "India": "https://gateway.isolarcloud.in",
}
DEFAULT_SERVER = "China"

CONF_SERVER = "server"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_DEVICE_POINTS = "device_points"

DEFAULT_SCAN_INTERVAL = 300

# ---- 端点（全部实测可用）----
EP_LOGIN = "/v1/userService/login"
EP_PS_LIST = "/v1/powerStationService/getSimplestPsList"
EP_PS_SUMMARY = "/v1/powerStationService/getOwnerPSListSummaryInfo"
EP_PS_STATUS_COUNT = "/v1/powerStationService/getPsStatusCountNova"
EP_PS_DETAIL = "/v1/powerStationService/getPsDetailWithPsType"
EP_PS_PRODUCTION = "/v1/powerStationService/getPsProductionInfo"
EP_PS_CURVE = "/v1/powerStationService/getPsOverviewCurveData"
EP_PS_FLOW = "/v1/powerStationService/getPsEnergyFlowDiagramStyle"
EP_PS_WEATHER = "/v1/powerStationService/getPsWeatherInfo"

EP_DEV_LIST = "/v1/devService/getPsAllDeviceListNew"
EP_DEV_TYPES = "/v1/devService/getPsAllDeviceTypeList"
EP_DEV_POINTS = "/v1/devService/getDevicePointsByGroupNova"
EP_DEV_DETAIL = "/v1/devService/consumerFacing/getDeviceDetail"
EP_DEV_QUICK = "/v1/devService/getQuickSettingsList"
EP_DEV_CHECK_REMOTE = "/v1/devService/checkDeviceRemoteControl"
EP_DEV_PARAM_ISSUE = "/v1/devService/paramSetIssueInstruction"
EP_DEV_SELFCHECK = "/v1/devService/setOneClickDeviceSelfCheck"

EP_FAULT_LIST = "/v1/faultService/getPsFaultList"
EP_FAULT_UNREAD = "/v1/faultService/getNotReadFaultCount"
EP_MSG_COUNT = "/v1/messageService/getUserMessageCount"

# ---- 电站点位 -> 实体定义 ----
# 数据来源：getPsDetailWithPsType 的 pXXXXX_map_virgin = {"value": "...", "unit": "..."}
# 结构：point_id -> (名称, device_class, state_class, 缩放倍数, 单位, 所需能力)
# 缩放倍数把原始单位换算为目标单位（Wh->kWh 用 0.001）
# 所需能力为 None 表示纯光伏并网即可；否则需 detail 中对应标志为真
PLANT_POINT_DEFS: dict[str, tuple[str, str | None, str | None, float, str, str | None]] = {
    # 发电（所有电站都有）
    "83022": ("今日发电量", "energy", "total_increasing", 0.001, "kWh", None),
    "83024": ("累计发电量", "energy", "total_increasing", 0.001, "kWh", None),
    "83033": ("当前功率", "power", "measurement", 0.001, "kW", None),
    "83202": ("装机容量", "power", "measurement", 0.001, "kW", None),
    # 用电 / 电网（需要电表 has_ammeter=1）
    "83118": ("今日用电量", "energy", "total_increasing", 0.001, "kWh", "ammeter"),
    "83124": ("累计用电量", "energy", "total_increasing", 0.001, "kWh", "ammeter"),
    "83102": ("今日购电量", "energy", "total_increasing", 0.001, "kWh", "ammeter"),
    "83120": ("累计购电量", "energy", "total_increasing", 0.001, "kWh", "ammeter"),
    "83119": ("今日上网电量", "energy", "total_increasing", 0.001, "kWh", "ammeter"),
    "83122": ("累计上网电量", "energy", "total_increasing", 0.001, "kWh", "ammeter"),
    "83076": ("负载功率", "power", "measurement", 0.001, "kW", "ammeter"),
    "83081": ("电网功率", "power", "measurement", 0.001, "kW", "ammeter"),
    "83128": ("并网功率", "power", "measurement", 0.001, "kW", "ammeter"),
    # 储能（需要 PCS / 电池）
    "83232": ("电池SOC", "battery", "measurement", 1, "%", "pcs"),
    "83238": ("储能有功功率", "power", "measurement", 0.001, "kW", "pcs"),
    "83239": ("储能无功功率", "reactive_power", "measurement", 0.001, "kvar", "pcs"),
    "83241": ("累计充电量", "energy", "total_increasing", 0.001, "kWh", "pcs"),
    "83242": ("累计放电量", "energy", "total_increasing", 0.001, "kWh", "pcs"),
    "83243": ("今日充电量", "energy", "total_increasing", 0.001, "kWh", "pcs"),
    "83244": ("今日放电量", "energy", "total_increasing", 0.001, "kWh", "pcs"),
    "83532": ("储能功率", "power", "measurement", 0.001, "kW", "pcs"),
    "83548": ("充放电次数", None, "total_increasing", 1, "次", "pcs"),
}

# 详情接口里的非点位标量字段 -> 实体
SCALAR_DEFS: dict[str, tuple[str, str | None, str | None, float, str]] = {
    "equivalent_hour": ("等效利用小时", "duration", "measurement", 1, "h"),
    "month_energy": ("本月发电量", "energy", "total_increasing", 1, "kWh"),
    "month_income": ("本月收益", "monetary", "total_increasing", 1, "CNY"),
    "total_energy": ("累计发电量(万度)", "energy", "total_increasing", 1, "万kWh"),
    "co2_reduce_total": ("累计减排CO2", "weight", "total_increasing", 1, "t"),
    "coal_reduce_total": ("累计节约标准煤", "weight", "total_increasing", 1, "t"),
    "meter_reduce_total": ("累计等效里程", None, "total_increasing", 1, "km"),
    "design_capacity": ("设计装机容量", "power", "measurement", 1, "kW"),
    "run_days": ("运行天数", None, "total_increasing", 1, "d"),
}

# ---- 逆变器/设备点位 -> 实体定义 ----
# 数据来源：getDevicePointsByGroupNova(ps_key) 的 tiled_display_data
# 结构：point_id -> (名称, device_class, state_class, 缩放倍数, 单位)
DEVICE_POINT_DEFS: dict[int, tuple[str, str | None, str | None, float, str]] = {
    # 交流侧汇总
    24: ("总有功功率", "power", "measurement", 0.001, "kW"),
    14: ("总直流功率", "power", "measurement", 0.001, "kW"),
    25: ("总无功功率", "reactive_power", "measurement", 0.001, "kvar"),
    26: ("总功率因数", "power_factor", "measurement", 1, None),
    27: ("电网频率", "frequency", "measurement", 1, "Hz"),
    # 三相电压 / 电流
    18: ("A相电压", "voltage", "measurement", 1, "V"),
    19: ("B相电压", "voltage", "measurement", 1, "V"),
    20: ("C相电压", "voltage", "measurement", 1, "V"),
    21: ("A相电流", "current", "measurement", 1, "A"),
    22: ("B相电流", "current", "measurement", 1, "A"),
    23: ("C相电流", "current", "measurement", 1, "A"),
    # MPPT
    5: ("MPPT1电压", "voltage", "measurement", 1, "V"),
    6: ("MPPT1电流", "current", "measurement", 1, "A"),
    7: ("MPPT2电压", "voltage", "measurement", 1, "V"),
    8: ("MPPT2电流", "current", "measurement", 1, "A"),
    # 组串
    96: ("组串1电压", "voltage", "measurement", 1, "V"),
    70: ("组串1电流", "current", "measurement", 1, "A"),
    97: ("组串2电压", "voltage", "measurement", 1, "V"),
    71: ("组串2电流", "current", "measurement", 1, "A"),
    98: ("组串3电压", "voltage", "measurement", 1, "V"),
    72: ("组串3电流", "current", "measurement", 1, "A"),
    99: ("组串4电压", "voltage", "measurement", 1, "V"),
    73: ("组串4电流", "current", "measurement", 1, "A"),
    # 发电量 / 运行
    1: ("当日发电量", "energy", "total_increasing", 1, "kWh"),
    2: ("累计发电量", "energy", "total_increasing", 1000, "kWh"),
    44: ("日运行时间", "duration", "measurement", 1, "h"),
}

# 文本型点位（不参与数值换算）
DEVICE_TEXT_POINTS: dict[int, str] = {
    29: "运行状态",
}

# 逆变器运行状态文本
INVERTER_RUN_STATE: dict[str, str] = {
    "并网运行": "并网运行",
    "待机": "待机",
    "停机": "停机",
    "故障": "故障",
    "限功率运行": "限功率运行",
}

UNIT_MAP: dict[str, str] = {
    "energy": "kWh",
    "power": "kW",
    "reactive_power": "kvar",
    "battery": "%",
    "h": "h",
    "monetary": "CNY",
    "weight": "t",
    "d": "d",
}

DEVICE_TYPES: dict[str, str] = {
    "1": "逆变器", "2": "集装箱", "3": "并网点", "4": "汇流箱",
    "5": "气象站", "6": "变压器", "7": "电表", "8": "UPS",
    "9": "数据采集器", "10": "组串", "11": "电站", "12": "电路保护",
    "13": "分体设备", "14": "储能系统", "16": "EMU", "17": "单元",
    "18": "温湿度传感器", "19": "智能配电柜", "20": "显示设备",
    "21": "交流配电柜", "22": "通信模块", "23": "系统BMS", "24": "阵列BMS",
    "25": "DC/DC", "26": "能量管理系统", "27": "跟踪系统", "28": "风能变流器",
    "37": "储能系统2", "43": "电池", "44": "电池簇管理单元",
    "45": "本地控制器", "52": "电池系统控制器",
}

DEVICE_STATUS: dict[str, str] = {
    "0": "离线", "1": "在线", "2": "待机", "3": "运行",
    "4": "故障", "5": "告警",
}

FAULT_STATUS: dict[str, str] = {
    "1": "故障", "2": "告警", "3": "正常", "4": "正常",
}

# ---- 服务 ----
SERVICE_REFRESH = "refresh"
SERVICE_SET_PARAM = "set_param"
SERVICE_SELF_CHECK = "start_self_check"
