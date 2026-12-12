#   AUTO-MAS: A Multi-Script, Multi-Config Management and Automation Software
#   Copyright © 2025-2026 AUTO-MAS Team
#   SPDX-License-Identifier: AGPL-3.0-or-later

"""MSS（MaaStellaSora / 星塔旅人）专项插件。

MSS 托管跑本包自己的两层流程（``manager.MSSManager`` → ``account_run.MSSAccountRun``，配置只经
``config_view`` 读写）；项目更新、运行池、agent 环境、worker 运行经 MFW 三块积木插件的服务调（``services.SLOT``，
不导入那三个包），判定、记账、通知正文等取专项共用库与两块解析库。规则常量与项目判据在 ``rules.py``，排队列的
前后两段（活动探测前、后）在 ``arrange.py``。插件声明在 ``plugin.py``，执行外壳在 ``expander.py``，属主在
``owner.py``，服务槽在 ``services.py``，配置类在 ``config.py``。
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from auto_mas_core import PLUGIN_API_VERSION

    from .plugin import Plugin as PLUGIN

__all__ = ["PLUGIN", "PLUGIN_API_VERSION"]


def __getattr__(name: str):
    """只在宿主读取插件声明时加载 SDK，离线排队列只需解析库。"""
    if name == "PLUGIN":
        from .plugin import Plugin

        return Plugin
    if name == "PLUGIN_API_VERSION":
        from auto_mas_core import PLUGIN_API_VERSION

        return PLUGIN_API_VERSION
    raise AttributeError(name)
