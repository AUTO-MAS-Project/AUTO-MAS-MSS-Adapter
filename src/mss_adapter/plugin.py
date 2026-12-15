#   AUTO-MAS: A Multi-Script, Multi-Config Management and Automation Software
#   Copyright © 2025-2026 AUTO-MAS Team
#   SPDX-License-Identifier: AGPL-3.0-or-later

"""MSS 专项插件声明：托管 / 账号 / 计划表类型、属主服务、执行外壳（取代宿主 ``app/task/MSS/registration.py``）。

规则 L：本模块和它顶层的整条导入链里不出现别的插件包（三块积木、另两个专项）。三块服务插件只经服务调
（``services.SLOT``：启用时绑宿主给的解析器、停用时解）；属主是专项共用库的新形 ``ConfigOwner``（``owner.OWNER``），
由宿主发布属主服务。共用库绑定配置集合信号，``hooks`` 判定游戏类型和桌面分身能力。
"""

from __future__ import annotations

from auto_mas_core import (
    Config,
    ScriptAdapterPlugin,
    ScriptTypeDecl,
    TaskMode,
)
from fastapi import APIRouter
from maafw_adapter_kit.config_signals import bind_config_signals, require_config_signals
from maafw_adapter_kit.owner_entry import OwnerServiceMixin, owner_provides

from . import hooks as _hooks
from . import owner as _owner
from .config import MSSConfig, MSSPlanConfig, MSSUserConfig
from .expander import MSSExpander, prefetch_check, running_count
from .panel_api import router as panel_router
from .restore import RESTORE_POOLS
from .services import PLUGIN_ID, REQUIRES, SLOT, client

# 宿主还内置 MSS 时，同名类型会冲突（add_type 直接抛错）：拒绝加载，提示换到让位分支。
_builtin = (
    getattr(getattr(Config, "ScriptConfig", None), "entry_types", None) or {}
).get("MSSConfig")
if _builtin is not None and _builtin.__module__.startswith("app."):
    raise ImportError("当前 AUTO-MAS 仍内置 MFW / M9A / MSS，请换到让位分支")

# 旧宿主缺少这组能力时无法补默认队列，也无法安全保存账号快照。
require_config_signals()


router = APIRouter()
router.include_router(
    panel_router, prefix=f"/api/plugin/{PLUGIN_ID}", include_in_schema=False
)


class Plugin(OwnerServiceMixin, ScriptAdapterPlugin):
    script_type_key = "MSS"
    requires = REQUIRES
    wants = ()
    provides_services = owner_provides(_owner.MSS_OWNER)
    owner_entry = _owner.OWNER
    api_router = router
    decl = ScriptTypeDecl(
        script_type=MSSConfig,
        user_type=MSSUserConfig,
        expander_class=MSSExpander,
        plan_type=MSSPlanConfig,
        supported_modes=(TaskMode.AUTO_PROXY,),
        prefetch_check=prefetch_check,
        supports_mod_avd=True,
        activity_game="stellasora",
        execution_session_check=_hooks.execution_session_check,
        first_account_mode="wizard",
        restore_pools=RESTORE_POOLS,
    )

    async def pre_enable(self) -> None:
        """挂关联集合：账号的计划表引用（``Info.PlanMode``）与 ``config_view.plan_slot`` 都经它取。"""
        refs = {
            "PlanConfig": Config.PlanConfig,
            "games": Config.GameConfig,
            "ScriptConfig": Config.ScriptConfig,
        }
        MSSConfig.related_config = refs
        MSSUserConfig.related_config = refs

    async def on_enable(self) -> None:
        # 只有启用成功后宿主才会发布 provides_services，失败时不会留下属主登记。
        SLOT.bind(self.services)
        try:
            self._disconnect_config_signals = bind_config_signals(
                Config.ScriptConfig,
                MSSConfig,
                MSSUserConfig,
                owner=_owner.MSS_OWNER,
                client=client,
            )
        except BaseException:
            await self._release_bindings()
            raise

    async def on_disable(self) -> None:
        await self._release_bindings()

    async def on_fail_cleanup(self, during, lifecycle_context, exc) -> None:
        # on_enable 成功后，宿主仍可能在登记类型或挂载路由时失败。
        await self._release_bindings()

    async def on_teardown(self) -> None:
        # 退出时宿主不再调用 on_disable，仍须解绑本实例的信号和服务槽。
        await self._release_bindings()

    async def _release_bindings(self) -> None:
        if not SLOT.bound or SLOT.resolver() is not self.services:
            return
        try:
            if disconnect := getattr(self, "_disconnect_config_signals", None):
                disconnect()
                self._disconnect_config_signals = None
        finally:
            SLOT.unbind()

    async def teardown_blockers(self) -> list[str]:
        """还有 MSS 托管在跑时拒绝停用、重载、卸载（运行里直接用着本包和积木的模块）。"""
        count = running_count()
        return (
            [f"还有 {count} 个 MSS 托管正在运行，等它们结束后再操作"] if count else []
        )


__all__ = ["Plugin"]
