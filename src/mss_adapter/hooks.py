#   AUTO-MAS: A Multi-Script, Multi-Config Management and Automation Software
#   Copyright © 2025-2026 AUTO-MAS Team
#   SPDX-License-Identifier: AGPL-3.0-or-later

"""按 MSS 项目的控制器判定游戏类型与桌面分身能力。"""

from __future__ import annotations

from typing import Any

from auto_mas_core.host.utils import get_logger

logger = get_logger("配置管理")


# ---------------------------------------------------------------------------
# 账号
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# 按配置的判定（同步，在事件循环里执行，只做轻量读取）
# ---------------------------------------------------------------------------


def game_kind(script: Any, patch: dict[str, Any]) -> str | None:
    """所选控制器决定可绑的游戏类型：Adb 是 ``"emulator"``，其余是 ``"client"``。

    控制器取本次补丁里的 ``Info.Controller``，没有就取托管当前的；没选控制器、项目还没导入、interface 里没有
    这个控制器时返回 None（按静态的 ``game_kinds``，不拦）。
    """

    from maafw_interface.interface.loader import load_interface_model_cached
    from maafw_native.layout import view_dir

    info = patch.get("Info") if isinstance(patch, dict) else None
    controller = (
        info.get("Controller", script.Info.Controller)
        if isinstance(info, dict)
        else script.Info.Controller
    )
    if not controller:
        return None
    root = view_dir(str(script.uid))
    if not root.is_dir():
        return None
    interface = load_interface_model_cached(root)
    selected = next(
        (item for item in interface.controller if item.name == controller), None
    )
    if selected is None:
        return None
    return "emulator" if selected.type == "Adb" else "client"


def desktop_session(script: Any) -> bool:
    """按运行时会选的控制器判定：是 Win32 才能进桌面分身；项目读不出来时不支持。"""

    from auto_mas_core.host.task_game import game_is_emulator
    from maafw_interface.interface.service import MaaFWInterfaceService
    from maafw_interface.runner.run_plan import (
        _select_controller,
        resolve_run_selection,
    )
    from maafw_native.layout import view_dir

    # 视图目录放在 try 外：托管 ID 不对时照旧往外抛，不当成「不支持」（原来那份抛的不是 ValueError）。
    root = view_dir(str(script.uid))
    try:
        interface = MaaFWInterfaceService().load(root)
        name, _ = resolve_run_selection(
            interface,
            configured_controller=str(script.Info.Controller),
            emulator_selected=game_is_emulator(script),
            configured_resource=str(script.Info.Resource),
        )
        return _select_controller(interface, name).type == "Win32"
    except (OSError, ValueError):
        return False


__all__ = [
    "desktop_session",
    "game_kind",
]
