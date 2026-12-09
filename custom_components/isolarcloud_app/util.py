"""纯函数工具（不依赖 HomeAssistant，便于离线验证）。"""

from __future__ import annotations

from typing import Any


def detect_capabilities(detail: dict) -> dict[str, bool]:
    """从电站详情判断能力边界。

    纯光伏并网电站：has_ammeter=0、is_have_pcs=0、电池容量=0，
    此时用电/购电/上网/储能类点位永远为 "--"，不应创建实体。
    """

    def truthy(val: Any) -> bool:
        if isinstance(val, dict):
            val = val.get("value")
        try:
            return float(val or 0) > 0
        except (TypeError, ValueError):
            return False

    return {
        "ammeter": truthy(detail.get("has_ammeter")),
        "pcs": truthy(detail.get("is_have_pcs")),
        "battery": truthy(detail.get("design_capacity_battery")),
        "es_inverter": truthy(detail.get("is_have_es_inverter")),
    }


def capability_ok(capabilities: dict[str, bool], need: str | None) -> bool:
    """判断某个点位在当前电站是否有数据可能。"""
    if not need:
        return True
    if need == "ammeter":
        return bool(capabilities.get("ammeter"))
    if need == "pcs":
        return bool(
            capabilities.get("pcs")
            or capabilities.get("battery")
            or capabilities.get("es_inverter")
        )
    return True


def virgin_value(detail: dict, point: str) -> float | None:
    """从详情里取 pXXXXX_map_virgin 的数值。

    结构：{"p83022_map_virgin": {"value": "3700", "unit": "Wh"}}
    也兼容直接数值。
    """
    for key in (f"p{point}_map_virgin", f"p{point}"):
        v = detail.get(key)
        if v is None:
            continue
        raw = v.get("value") if isinstance(v, dict) else v
        if raw is None or raw in ("--", "", "None"):
            continue
        try:
            return float(raw)
        except (TypeError, ValueError):
            continue
    return None


def scalar_value(detail: dict, field: str) -> float | None:
    """取详情里的标量字段（可能是 {"value","unit"} 或纯数值）。"""
    v = detail.get(field)
    if v is None:
        return None
    raw = v.get("value") if isinstance(v, dict) else v
    if raw is None or raw in ("--", "", "None"):
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def device_points_map(points_response: dict) -> tuple[dict[int, float], dict[int, str]]:
    """把 getDevicePointsByGroupNova 的响应拍平成 (数值, 文本)。"""
    numeric: dict[int, float] = {}
    text: dict[int, str] = {}
    for group in points_response.get("group_data_list") or []:
        for item in group.get("tiled_display_data") or []:
            try:
                pid = int(item.get("point_id"))
            except (TypeError, ValueError):
                continue
            raw = item.get("value")
            if raw is None or raw in ("--", ""):
                continue
            try:
                numeric[pid] = float(raw)
            except (TypeError, ValueError):
                text[pid] = str(raw)
    return numeric, text


def curve_values(curve: dict, key: str = "pv_power") -> list[float]:
    """从电站曲线里取某个 key 的数值序列。"""
    for c in curve.get("curves") or []:
        if c.get("key") == key:
            out: list[float] = []
            for v in c.get("values") or []:
                try:
                    out.append(float(v))
                except (TypeError, ValueError):
                    out.append(0.0)
            return out
    return []
