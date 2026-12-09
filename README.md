![iSolarCloud](assets/logo.png)

# iSolarCloud-ha

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![Version](https://img.shields.io/badge/version-0.2.1-blue.svg)](https://github.com/lighu36/iSolarCloud-ha/releases)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

阳光电源 **iSolarCloud（阳光云）** 电站接入 Home Assistant 的自定义集成。

通过 iSolarCloud 手机 App 使用的 **私有移动端 API** 获取数据，而非官方的 OpenAPI，
因此可以获得**电站级 + 设备级**的完整数据，包括逆变器的实时运行参数。

> ⚠️ 本项目使用非公开接口，**仅供个人自用学习**。请在使用前阅读文末[免责声明](#免责声明)。

---

## 目录

- [功能特性](#功能特性)
- [安装](#安装)
- [配置](#配置)
- [实体清单](#实体清单)
- [服务](#服务)
- [常见问题](#常见问题)
- [技术说明](#技术说明)
- [免责声明](#免责声明)
- [致谢](#致谢)

---

## 功能特性

- ✅ **电站级数据**：发电量、当前功率、装机容量、收益、环保统计、运行天数
- ✅ **设备级数据**：逆变器 27 个实时点位（三相电压电流、MPPT、组串、功率因数、频率等）
- ✅ **能力自适应**：自动识别电站是否配有电表/储能，只创建有数据的实体，不留一堆「不可用」
- ✅ **功率曲线**：当前功率实体附带当日功率曲线数据，可直接用于 ApexCharts 等卡片
- ✅ **故障与告警**：未读告警数、电站故障状态、设备在线状态
- ✅ **多服务器**：中国 / 国际 / 欧洲 / 澳洲 / 印度
- ✅ **无需加密信封**：明文 JSON 请求，不依赖任何第三方服务或云端中转
- ✅ **无额外依赖**：`requirements` 为空，纯标准库 + HA 内置 aiohttp

## 安装

### 方式一：HACS（推荐）

1. 打开 HACS → 集成 → 右上角 `⋮` → **自定义存储库**
2. 填入 `https://github.com/lighu36/iSolarCloud-ha`，类别选择 **Integration**
3. 搜索 `iSolarCloud` → 下载
4. **重启 Home Assistant**

### 方式二：手动安装

1. 下载本仓库的 [Release](https://github.com/lighu36/iSolarCloud-ha/releases) 压缩包，或直接克隆仓库
2. 把 `custom_components/isolarcloud_app/` 整个目录复制到 HA 配置目录下的 `custom_components/`

   ```
   /config/custom_components/isolarcloud_app/
   ├── __init__.py
   ├── api.py
   ├── binary_sensor.py
   ├── config_flow.py
   ├── const.py
   ├── coordinator.py
   ├── manifest.json
   ├── sensor.py
   ├── services.py
   ├── services.yaml
   ├── util.py
   └── translations/
   ```

3. **重启 Home Assistant**（不是重载集成，新增集成必须重启）

## 配置

1. 设置 → 设备与服务 → **添加集成**
2. 搜索 `iSolarCloud`
3. 填写：

   | 字段 | 说明 |
   |---|---|
   | 服务器 | 国内用户选 `China`；海外按所在区域选择 |
   | 账号 | iSolarCloud App 登录用的手机号或邮箱 |
   | 密码 | iSolarCloud App 登录密码 |

4. 提交后会自动登录验证并拉取电站列表

> 账号密码与手机 App **完全一致**。凭据仅保存在 HA 的配置条目中，不会上传到任何第三方。

### 修改轮询间隔

集成 → 配置 → 轮询设置，可设置 60–3600 秒（默认 300 秒）。

> 阳光云接口对请求频率有限制，不建议低于 60 秒。逆变器数据本身也是每 5 分钟刷新一次，
> 设得过短不会更快，只会增加被限流的风险。

## 实体清单

### 电站级

| 实体 | 单位 | 说明 |
|---|---|---|
| 今日发电量 | kWh | 当日累计发电 |
| 累计发电量 | kWh | 电站生命周期累计 |
| 当前功率 | kW | 实时功率，附带当日曲线 |
| 装机容量 | kW | 直流侧装机 |
| 等效利用小时 | h | 当日等效满发小时 |
| 本月发电量 | kWh | |
| 本月收益 | CNY | |
| 累计发电量(万度) | 万kWh | 详情接口原始口径 |
| 累计减排CO2 | t | |
| 累计节约标准煤 | t | |
| 累计等效里程 | km | 环保等效里程 |
| 设计装机容量 | kW | |
| 运行天数 | d | |
| 电站状态 | — | 正常 / 告警 / 故障 / 离线 |
| 故障告警 | — | 二进制传感器，有告警时 `on` |
| 在线 | — | 二进制传感器，连通性 |

**「电站状态」实体的属性**包含：装机容量、运行天数、安装日期、经纬度、逆变器型号、
在线设备数、离线设备数、未读告警、未读消息、有电表、有储能。

**「当前功率」实体的属性**包含：`curve_timestamps`（时间戳数组）、
`curve_values_w`（功率数组，单位 W）、`peak_today_w`（当日峰值 W）。

### 设备级（逆变器）

实测阳光 **SG15T-CN** 共 27 个点位：

| 分组 | 实体 |
|---|---|
| 功率 | 总有功功率 (kW)、总直流功率 (kW)、总无功功率 (kvar)、总功率因数、电网频率 (Hz) |
| 三相电压 | A相电压、B相电压、C相电压 (V) |
| 三相电流 | A相电流、B相电流、C相电流 (A) |
| MPPT | MPPT1电压/电流、MPPT2电压/电流 |
| 组串 | 组串1–4 电压 (V) / 电流 (A) |
| 发电 | 当日发电量 (kWh)、累计发电量 (kWh)、日运行时间 (h) |
| 状态 | 运行状态（并网运行 / 待机 / 停机 / 故障 / 限功率运行） |

> 不同型号逆变器点位数不同，未在 `const.py` 中定义的点位不会生成实体。
> 如果你的机型点位不同，欢迎提 Issue 附上 `getDevicePointsByGroupNova` 的响应。

### 能力自适应说明

集成会读取电站详情里的能力标志，决定是否创建相应实体：

| 标志 | 含义 | 为 0 时跳过的实体 |
|---|---|---|
| `has_ammeter` | 是否配有并网电表 | 今日/累计用电量、今日/累计购电量、今日/累计上网电量、负载功率、电网功率、并网功率 |
| `is_have_pcs`<br>`design_capacity_battery`<br>`is_have_es_inverter` | 是否配有储能 | 电池SOC、储能功率、储能有功/无功功率、累计/今日充放电量、充放电次数 |

**纯光伏并网电站**（`has_ammeter=0`、`is_have_pcs=0`、电池容量 0）这些点位在接口里
永远返回 `"--"`，因此本集成**不会创建**这些实体。

若你日后加装了电表或储能，重载集成后对应实体会自动出现（22 个点位全部已预置）。

## 服务

| 服务 | 参数 | 说明 |
|---|---|---|
| `isolarcloud_app.refresh` | 无 | 立即从阳光云拉取最新数据 |
| `isolarcloud_app.set_param` | `ps_key`<br>`params` | 向设备下发参数设置指令 |
| `isolarcloud_app.start_self_check` | `ps_key` | 对设备启动一键自检 |

`ps_key` 形如 `1234567_1_1_1`，可在设备「状态」实体的属性里查到。

`set_param` 调用示例：

```yaml
service: isolarcloud_app.set_param
data:
  ps_key: "1234567_1_1_1"
  params:
    - point_id: "24"
      value: "1000"
```

> ⚠️ 参数下发涉及真实设备操作，**请务必确认 point_id 含义后再调用**。
> 写错参数可能导致逆变器进入非预期工作状态。

## 常见问题

### 登录失败，提示「账号或密码错误」

- 确认用的是 iSolarCloud **App** 的账号，不是网页版企业账号
- 连续输错会触发锁定（`login_state=2`），需等待或到 App 内解锁
- 海外账号请选对服务器，选错服务器会提示凭据错误

### 所有实体都是「不可用」

- 检查逆变器是否在线（App 里能否看到实时数据）
- 设备离线时接口不返回实时点位，集成会标记实体不可用，这是正常行为

### 为什么没有「用电量」「电网功率」「电池SOC」

你的电站是**纯光伏并网、无电表无储能**。见上文[能力自适应说明](#能力自适应说明)。
这些数据在阳光云接口层面就不存在，不是本集成的问题。

### 功率数据更新很慢

阳光云的逆变器数据本身约 **5 分钟**上报一次，这是设备侧的上报周期，
与集成的轮询间隔无关。把 `scan_interval` 调到 60 秒也不会更快。

### HACS 安装报「missing the hacs.json file」

- 确认 `hacs.json` 在仓库**根目录**（本仓库已正确放置）
- 国内网络环境下 `raw.githubusercontent.com` 可能被阻断，导致 HACS 读取 `hacs.json` 失败。
  解决办法：在 HACS / 插件市场的设置里把下载源切换到国内镜像（如 `hasscn`）。

## 技术说明

### 为什么不用官方 OpenAPI

阳光电源官方 OpenAPI（`/openapi/platform/*`）需要申请 ApplicationId 授权，
且**只能拿到电站级汇总数据**，没有设备级实时点位、没有参数设置、没有告警明细。

本集成逆向自 Android App（`com.isolarcloud.manager`）的私有移动端 API（`/v1/*`），
能力完整得多。

### 关键接口备忘

| 用途 | 端点 | 关键参数 |
|---|---|---|
| 登录 | `/v1/userService/login` | `user_account` / `user_password` |
| 电站列表 | `/v1/powerStationService/getSimplestPsList` | 无 |
| 电站详情 | `/v1/powerStationService/getPsDetailWithPsType` | `ps_id` |
| 功率曲线 | `/v1/powerStationService/getPsOverviewCurveData` | `psId`（驼峰）+ `dateType` + `dateId` |
| 设备列表 | `/v1/devService/getPsAllDeviceListNew` | `ps_id` |
| 设备实时点位 | `/v1/devService/getDevicePointsByGroupNova` | **`ps_key`** |

### 踩过的坑（供后来者参考）

1. **电站列表**必须用 `getSimplestPsList`，`getPsListNova` 对家庭账号返回空列表
2. **设备点位**必须传 `ps_key`（形如 `1234567_1_1_1`），传 `ps_id` / `dev_id` 只会返回 `{"code":"0"}`
3. **登录成败**看 `result_data.login_state`（`1` 成功 / `-1` 凭据错 / `2` 锁定），
   `result_code` 恒为 `"1"`，不能用来判断
4. **点位取值**统一用 `pXXXXX_map_virgin`（原始值），不要用 `_map`（含中文单位字符串，难解析）
5. **能量流接口** `getPsEnergyFlowDiagramStyle` 只返回样式配置，不含实际功率数据
6. 请求头**不要带** `x-access-key`，会触发 `E912` / `E914` 错误
7. `x-sign-code` 网关不校验，填 `0` 或不发都可以
8. `getPsOverviewCurveData` 的参数是**驼峰** `psId`/`dateType`/`dateId`，
   而其它接口是**下划线** `ps_id`/`date_type`/`date_id`，同一个 API 里两套命名，非常容易踩坑
9. **子类漏写 `__init__` 会拖垮整个平台**：文本点位传感器 `ISolarCloudDeviceTextSensor`
   直接继承基类却只传 7 个参数（基类需要 9 个），抛 `TypeError` 导致
   `Failed to set up the isolarcloud_app sensor platform`，全部实体都不出现。
   v0.2.1 起每个实体构造都用 `_safe_make()` 包了一层，单个实体出错只记日志并跳过，
   不会再让整个平台挂掉

## 更新日志

### v0.2.1

- **修复**：`ISolarCloudDeviceTextSensor` 缺少 `__init__`，参数个数与基类不匹配，
  导致 sensor 平台初始化直接失败（`ConfigEntryError: Failed to set up the
  isolarcloud_app sensor platform`），所有实体不可用
- **加固**：实体构造统一走 `_safe_make()`，单个实体异常不再影响整个平台
- 新增离线实体构造测试 `test_entities_offline.py`，覆盖纯光伏 / 带储能 / 无曲线三种场景

### v0.2.0

- 首个可用版本：电站级 + 设备级实体、能力自适应、功率曲线、服务调用

## 免责声明

**请在使用前仔细阅读以下内容。使用本项目即表示你已理解并接受全部条款。**

1. **非官方项目**。本项目由个人开发者独立维护，与阳光电源股份有限公司
   （Sungrow Power Supply Co., Ltd.）**没有任何关联**，未获得其授权、认可或支持。
   "iSolarCloud"、"Sungrow"、"阳光电源" 等名称与商标归其各自所有者所有。

2. **使用非公开接口**。本项目通过逆向分析客户端程序，使用了阳光云**未公开的私有 API**。
   此类接口：
   - 可能随时变更、限流、封禁，**不保证长期可用**
   - 可能违反阳光电源的服务条款（ToS）
   - 使用风险由使用者**自行承担**

3. **账号风险**。本项目需要你的 iSolarCloud 账号密码。虽然凭据仅保存在你本地的
   Home Assistant 配置中，但**频繁请求可能触发风控**，导致账号被临时限制或锁定。
   建议不要将轮询间隔设置得过短。**因账号被限制、封禁造成的任何损失，本项目不承担责任。**

4. **设备操作风险**。`set_param`、`start_self_check` 等服务会向**真实的光伏设备**
   下发指令。参数填写错误可能导致设备异常运行、发电损失甚至硬件损坏。
   **使用前请务必确认参数含义，因误操作造成的任何后果由使用者自行承担。**
   本项目作者强烈建议：**不要在未理解参数含义的情况下调用写操作服务。**

5. **数据准确性**。本项目展示的数据来自阳光云接口，可能存在延迟、缺失或错误。
   **请勿将本项目的任何数据用于结算、验收、法律举证或任何具有财务/法律后果的用途。**
   涉及发电量结算、补贴申报等场景，请以阳光云官方渠道出具的正式数据为准。

6. **无担保**。本软件按"原样"（AS IS）提供，不附带任何明示或暗示的担保，
   包括但不限于适销性、特定用途适用性和非侵权的担保。

7. **责任限制**。在任何情况下，作者或版权持有人均不对因本软件或本软件的使用
   或其他交易所产生的任何索赔、损害或其他责任承担责任，无论是在合同诉讼、
   侵权行为或其他方面。

8. **合规使用**。使用者应自行确保其使用行为符合当地法律法规及与阳光电源的协议约定。
   **请勿将本项目用于任何商业用途或大规模数据采集。**

9. **数据处理**。本项目不收集、不上传、不存储任何用户数据。
   所有通信直接发生在你的 Home Assistant 与阳光云服务器之间。

**如果你不同意上述任何条款，请立即停止使用并删除本项目。**

## 致谢

- [Home Assistant](https://www.home-assistant.io/) — 优秀的开源智能家居平台
- [HACS](https://hacs.xyz/) — 社区插件商店
- [bugjam/hass-isolarcloud](https://github.com/bugjam/hass-isolarcloud) — 早期基于 OpenAPI 的集成，提供了参考
- [MickMake/GoSungrow](https://github.com/MickMake/GoSungrow) — 提供了 Android appkey 的线索

## License

[MIT](LICENSE)

---

**如果这个项目帮到了你，欢迎点个 ⭐ Star。**
