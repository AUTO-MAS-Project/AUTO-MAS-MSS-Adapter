#   AUTO-MAS: A Multi-Script, Multi-Config Management and Automation Software
#   Copyright © 2025-2026 AUTO-MAS Team
#   SPDX-License-Identifier: AGPL-3.0-or-later

"""按运行计划选择的控制器判定 MSS 桌面分身能力。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal


def desktop_session_check(
    script: Any, elevated: bool
) -> Callable[[], Literal["unsupported_config"] | None]:
    """同步取得当前配置，宿主可将项目视图读取推迟到工作线程。"""
    from auto_mas_core.host.task_game import game_is_emulator
    from maafw_interface.interface.loader import load_interface_model_cached
    from maafw_interface.runner.run_plan import (
        _select_controller,
        resolve_run_selection,
    )
    from maafw_native.layout import view_dir

    script_id = str(script.uid)
    controller = str(script.Info.Controller)
    resource = str(script.Info.Resource)
    emulator_selected = game_is_emulator(script)

    def probe() -> Literal["unsupported_config"] | None:
        try:
            root = view_dir(script_id)
            if not root.is_dir():
                return "unsupported_config"
            interface = load_interface_model_cached(root)
            name, _ = resolve_run_selection(
                interface,
                configured_controller=controller,
                emulator_selected=emulator_selected,
                configured_resource=resource,
            )
            if _select_controller(interface, name).type == "Win32":
                return None
        except (OSError, ValueError):
            # 未导入或无法解析的项目不能派到分身。
            return "unsupported_config"
        return "unsupported_config"

    return probe


__all__ = ["desktop_session_check"]
