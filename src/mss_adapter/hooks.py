#   AUTO-MAS: A Multi-Script, Multi-Config Management and Automation Software
#   Copyright © 2025-2026 AUTO-MAS Team
#   SPDX-License-Identifier: AGPL-3.0-or-later

"""MSS 托管的生命周期钩子与按配置的判定（``plugin.Plugin`` 的钩子方法与 ``ScriptTypeDecl`` 调这里）。

内置时这些事由宿主给 MFW 家族绑的配置回调做（宿主迁移分支 ``app/task/MaaFW/seams/config_handler.py``、
``script_lifecycle.py``，MSS 用通用版、属主名 ``mss_adapter``），插件版经 SDK 的托管生命周期钩子接上，
做的事与先后照旧：

- 保存账号前（``prepare_user_update``）：全局选项双写、任务快照里的密码字段加密（专项共用库 ``user_update``）；
  MSS 没有保存前的专项整理。
- 读账号前（``prepare_user_read``）、新账号提交后（``on_user_added``）：空任务队列按项目默认写成实打实的队列
  （专项共用库 ``default_snapshot``；项目还没导入时什么都不写，留到下一次）。
- 复制托管（``on_script_cloned``）：关掉目标的开发者模式，按来源挂的载荷给目标建视图、当场记下本属主。
- 删除托管（``on_script_removed``）：删掉这个托管的视图（视图记着别的属主时不删），再起一轮运行池对账。
- 复制、删除托管经项目服务（``script_cloned_*``、``script_removed_*``，``services.client``）。
- ``game_kind`` / ``desktop_session``：按托管所选控制器判定可绑的游戏类型、能不能进桌面分身（宿主
  ``config_handler.expected_game_kind`` 与 ``desktop_session/lifecycle.supports_task`` 里 MFW 那一段）。

规则 L：本模块顶层只导入标准库、SDK 与本包的轻量模块；专项共用库与解析库都在函数里现导入，三块服务插件
只经服务调。
"""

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
