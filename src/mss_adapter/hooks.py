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
]
