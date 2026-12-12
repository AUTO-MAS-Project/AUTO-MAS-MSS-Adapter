"""热重载保留 MSS 账号对计划表的引用。"""

import sys
from importlib.util import module_from_spec, spec_from_file_location

import pytest
from app.core import Config
from auto_mas_core import PlanEntry
from test_ui import mount_frontend

from mss_adapter import config


@pytest.mark.asyncio
async def test_plan_reference_survives_script_then_plan_reload(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    await mount_frontend(monkeypatch)
    pid, _ = await Config.add_plan("MSSPlanConfig")
    sid, _ = await Config.add_script("MSS")
    uid, user = await Config.add_user(
        str(sid), payload={"Info": {"PlanMode": str(pid)}}
    )
    assert user.Info.PlanMode == pid

    spec = spec_from_file_location(config.__name__, config.__file__)
    assert spec is not None and spec.loader is not None
    fresh = module_from_spec(spec)
    monkeypatch.setitem(sys.modules, config.__name__, fresh)
    spec.loader.exec_module(fresh)
    assert fresh.MSSPlanConfig is not config.MSSPlanConfig

    # 按宿主 ScriptAdapterRuntime 的实际顺序重建。此时计划表仍是旧类的实例。
    Config.ScriptConfig.reload_type(fresh.MSSConfig)
    await Config.ScriptConfig.commit()
    assert Config.ScriptConfig[sid].users[uid].Info.PlanMode == pid
    Config.PlanConfig.reload_type(fresh.MSSPlanConfig)
    await Config.PlanConfig.commit()
    assert isinstance(Config.PlanConfig[pid], fresh.MSSPlanConfig)
    current = Config.ScriptConfig[sid].users[uid]
    assert current.Info.PlanMode == pid

    class OtherPlanConfig(PlanEntry):
        pass

    Config.PlanConfig.add_type(OtherPlanConfig)
    await Config.PlanConfig.commit()
    foreign_id = Config.PlanConfig.add(OtherPlanConfig)
    await Config.PlanConfig.commit()
    current.Info.PlanMode = foreign_id
    await current.commit()
    assert current.Info.PlanMode == "Fixed"
    current.Info.PlanMode = pid
    await current.commit()
    assert current.Info.PlanMode == pid
    Config.PlanConfig.remove(pid)
    await Config.PlanConfig.commit()
    assert current.Info.PlanMode == "Fixed"
