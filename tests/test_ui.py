"""验证MSS 的编辑块、原生前端产物挂载和 wheel 分发。"""

import json
import os
import subprocess
import sys
from email.parser import BytesParser
from pathlib import Path
from shutil import copy2, copytree
from urllib.parse import urlsplit
from zipfile import ZipFile

import pytest
from app.api import plan_router, plugin_router, scripts_router
from app.api._config_editors import config_editor_context
from app.config import ConfigCollection, config_manager
from app.core import Config, Plugin
from app.core.i18n import I18nManager
from app.models.config import PluginRecord, PluginRegistryCollection
from app.plugin.calls import CallGate
from app.plugin.frontend import MountedFrontend
from app.plugin.http import HttpRegistry
from app.plugin.types import PluginState
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from maafw_adapter_kit.services import PROJECT_VIEW_ENSURE, Reply
from maafw_native.layout import view_dir

import mss_adapter
from mss_adapter import shell_api
from mss_adapter.config import MSSConfig, MSSPlanConfig
from mss_adapter.plugin import Plugin as Adapter

NAME = "mss_adapter"
SOURCE = Path(__file__).resolve().parents[1]
PACKAGE = Path(mss_adapter.__file__).resolve().parent
PAGES = {"script", "user", "plan"}
LOCALES = ("zh-CN", "en-US", "ja-JP")


def test_offline_rules_and_host_exports(tmp_path):
    """纯规则工具无须启动宿主，宿主仍能从包根读到同一份声明。"""
    import auto_mas_core
    import maafw_interface

    assert mss_adapter.PLUGIN is Adapter
    assert mss_adapter.PLUGIN_API_VERSION == auto_mas_core.PLUGIN_API_VERSION
    paths = [
        str(PACKAGE.parent),
        str(Path(maafw_interface.__file__).resolve().parents[1]),
    ]
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            "import sys; sys.path[:0] = sys.argv[1:]; "
            "from mss_adapter import rules, arrange; "
            "assert rules.TYPE_KEY == 'MSS' and callable(arrange.mss_arrange_head); "
            "assert not {'app', 'auto_mas_core', 'mss_adapter.plugin'} & sys.modules.keys()",
            *paths,
        ],
        cwd=tmp_path,
        check=True,
    )


async def mount_frontend(monkeypatch, *, script_payload=None):
    scripts = ConfigCollection.build([MSSConfig], payload=script_payload)
    plans = ConfigCollection.build([MSSPlanConfig])
    registry = PluginRegistryCollection.build()
    await plans.activate()
    if script_payload is None:
        await scripts.activate()
    await registry.activate()
    record_id = registry.add(
        PluginRecord,
        payload={"info": {"plugin_name": NAME, "state": PluginState.ENABLED}},
    )
    await registry.commit()
    adapter = Adapter()
    record = registry[record_id]
    record._plugin_cls = Adapter
    record._plugin = adapter
    monkeypatch.setattr(Config, "PlanConfig", plans)
    monkeypatch.setitem(config_manager._collections, "PlanConfig", plans)
    monkeypatch.setattr(Config, "ScriptConfig", scripts)
    monkeypatch.setitem(config_manager._collections, "ScriptConfig", scripts)
    monkeypatch.setattr(Config, "plugin_registry", registry)
    monkeypatch.setattr(Plugin, "script_types", {record.uid: Adapter.decl})
    await adapter.pre_enable()

    gate = CallGate()
    monkeypatch.setitem(Plugin._calls, record.uid, gate)
    frontend = MountedFrontend.load(PACKAGE, NAME, "MSS", "MSSPlanConfig", gate)
    assert frontend is not None
    assert frontend.diagnostics == []
    assert frontend.block_pages == frozenset()
    assert [
        (item.surface, item.scriptType, item.planType, item.page)
        for item in frontend.bindings
    ] == [
        ("script", "MSS", None, "script"),
        ("user", "MSS", None, "user"),
        ("plan", None, "MSSPlanConfig", "plan"),
    ]

    app = FastAPI()
    app.include_router(plugin_router)
    app.include_router(scripts_router)
    app.include_router(plan_router)
    http = HttpRegistry()
    monkeypatch.setattr(Plugin, "http", http)
    http.bind_app(app)
    http.mount(NAME, [], router=Adapter.api_router, frontend=frontend, gate=gate)
    return app, frontend


@pytest.mark.asyncio
async def test_built_panels_served_for_native_mount(monkeypatch, tmp_path):
    app, frontend = await mount_frontend(monkeypatch)
    root = f"/api/plugin/{NAME}/ui/{frontend.revision}"
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        for page in sorted(PAGES):
            page_info = frontend.pages[page]["web"]
            assert page_info.panelApi == 2
            assert page_info.entry == f"{page}.js"
            assert page_info.styles == [f"{page}.css"]

            js_resp = await client.get(f"{root}/{page}.js")
            assert js_resp.status_code == 200
            assert js_resp.headers["Content-Type"].startswith("text/javascript")
            assert js_resp.headers["X-Content-Type-Options"] == "nosniff"
            assert "__AUTO_MAS_PLUGIN_MODULE__" in js_resp.text
            assert "__AUTO_MAS_HOST__" in js_resp.text

            css_resp = await client.get(f"{root}/{page}.css")
            assert css_resp.status_code == 200
            assert css_resp.headers["Content-Type"].startswith("text/css")
            assert css_resp.headers["X-Content-Type-Options"] == "nosniff"

    for filename in ("zh_CN.json", "en.json", "ja.json"):
        (tmp_path / filename).write_text('{"core.test": "host"}', encoding="utf-8")
    manager = I18nManager(tmp_path)
    manager.set_package_roots({NAME: PACKAGE})
    for locale in LOCALES:
        messages, _ = await manager.get_messages(locale)
        panel = messages["plugins"][NAME]["panel"]
        assert panel["project"] and panel["queue"] and panel["plan"]["TribulationStage"]
        assert panel["mss"]["planHint"]


@pytest.mark.asyncio
async def test_editor_blocks_and_scoped_routes(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    app, frontend = await mount_frontend(monkeypatch)
    assert Adapter.decl.first_account_mode == "wizard"
    script_uid, script = await Config.add_script("MSS")
    script_id = str(script_uid)
    user_uid, user = await Config.add_user(script_id)
    user_id = str(user_uid)
    plan_uid, plan = await Config.add_plan("MSSPlanConfig")
    plan_id = str(plan_uid)
    plan_ui = config_editor_context(plan)
    assert plan_ui.blocks is None
    assert plan_ui.frontendSurfaces["plan"] == frontend.surface_mount(
        name=NAME, page="plan"
    )

    script_ui = config_editor_context(script)
    assert script_ui.blocks is None
    assert script_ui.frontendSurfaces["script"] == frontend.surface_mount(
        name=NAME, page="script"
    )

    ui = config_editor_context(user)
    assert ui.blocks is None
    assert ui.frontendSurfaces["user"] == frontend.surface_mount(name=NAME, page="user")
    assert [(pool.key, pool.kind) for pool in ui.backupTargets] == [
        ("mas", "user"),
        ("native", "script"),
    ]

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        editor = f"/api/plugin/{NAME}/editor"
        headers = {
            "X-Plugin-Ui-Provider": NAME,
            "X-Plugin-Ui-Activation": frontend.activation_id,
            "X-Plugin-Ui-Page": "script",
        }
        script_url = f"{editor}/script/{script_id}"
        user_url = f"{editor}/user/{script_id}/{user_id}"
        assert (await client.get(script_url, headers=headers)).json() == {
            "path": None,
            "preferAdb": False,
            "preview": None,
        }
        plan_url = f"{editor}/plan/{plan_id}"
        assert (await client.get(user_url, headers=headers)).status_code == 403
        assert (await client.get(plan_url, headers=headers)).status_code == 403
        headers["X-Plugin-Ui-Page"] = "user"
        response = await client.get(user_url, headers=headers)
        assert response.status_code == 200, response.text
        options = [{"label": plan.Info.Name, "value": plan_id}]
        assert response.json()["plans"] == options
        assert (
            await client.get(f"{user_url}/plans", headers=headers)
        ).json() == options
        response = await client.put(
            f"{user_url}/flavor",
            headers=headers,
            json={"planMode": plan_id},
        )
        assert response.status_code == 200, response.text
        assert user.Info.PlanMode == plan_uid
        templates = script.Task.Templates
        response = await client.put(
            f"{user_url}/templates",
            headers=headers,
            json={"before": templates, "templates": []},
        )
        assert response.status_code == 200, response.text
        assert response.json()["templates"] == script.Task.Templates
        response = await client.post(
            "/api/scripts/user/update",
            headers=headers,
            json={
                "scriptId": script_id,
                "userId": user_id,
                "data": {
                    "Device": {"AdbAddress": "127.0.0.1:5555"},
                    "Info": {"IfActivityFirst": False},
                },
            },
        )
        assert response.status_code == response.json()["code"] == 200, response.text
        assert user.Device.AdbAddress == "127.0.0.1:5555"
        assert user.Info.IfActivityFirst is False
        backup = await Config.ensure_config_backup(script_id, user_id, "mas")
        assert backup["created"]
        preview = await Config.get_config_backup_preview(
            script_id, user_id, backup["time"], "mas"
        )
        assert preview["data"]["sections"]
        await Config.update_user(
            script_id, user_id, {"Device": {"AdbAddress": "127.0.0.1:5556"}}
        )
        await Config.restore_config_backup(script_id, user_id, backup["time"], "mas")
        assert user.Device.AdbAddress == "127.0.0.1:5555"
        headers["X-Plugin-Ui-Page"] = "plan"
        response = await client.get(plan_url, headers=headers)
        assert response.status_code == 200, response.text
        assert response.json()["mode"] == "ALL"
        result = await client.post(
            "/api/plan/update",
            headers=headers,
            json={"planId": plan_id, "data": {"ALL": {"Key": {"FightTimes": 3}}}},
        )
        assert result.status_code == result.json()["code"] == 200, result.text
        assert plan.ALL.Key.FightTimes == 3
        headers["X-Plugin-Ui-Page"] = "user"
        headers["X-Plugin-Ui-Activation"] = "stale"
        assert (await client.get(user_url, headers=headers)).status_code == 409
        assert all(not path.startswith(editor) for path in app.openapi()["paths"])


@pytest.mark.asyncio
async def test_shell_apply_returns_committed_queue_without_secrets(
    monkeypatch, tmp_path
):
    """账号保存时双写全局选项，响应跟随实际快照，但不带账号密码及残留密文。"""
    monkeypatch.chdir(tmp_path)
    app, frontend = await mount_frontend(monkeypatch)
    script_uid, _ = await Config.add_script("MSS")
    script_id = str(script_uid)
    root = view_dir(script_id)
    instances = root / "config" / "instances"
    instances.mkdir(parents=True)
    (root / "interface.json").write_text(
        json.dumps(
            {
                "interface_version": 2,
                "name": "MaaStellaSora",
                "task": [{"name": "Daily", "entry": "Daily"}],
                "global_option": ["Login"],
                "option": {
                    "Login": {
                        "type": "input",
                        "inputs": [
                            {"name": "server"},
                            {"name": "password", "password": True},
                            {"name": "legacy"},
                        ],
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    (instances / "daily.json").write_text(
        json.dumps(
            {
                "InstanceName": "Morning",
                "TaskItems": [{"name": "Daily", "default_check": True}],
            }
        ),
        encoding="utf-8",
    )
    login = {
        "server": "A",
        "password": "mas-dpapi:test-secret",
        "legacy": "mas-dpapi:old-secret",
    }
    original = json.dumps({"globalOptions": {"Login": login}})
    user_uid, user = await Config.add_user(
        script_id, payload={"Task": {"TaskSnapshot": original}}
    )

    class ProjectService:
        async def run(self, operation, request):
            assert operation == PROJECT_VIEW_ENSURE
            return Reply(ok=True, data={"root": str(root)})

    monkeypatch.setattr(shell_api, "client", lambda _: ProjectService())
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            f"/api/plugin/{NAME}/editor/user/{script_id}/{user_uid}/shell/apply",
            headers={
                "X-Plugin-Ui-Provider": NAME,
                "X-Plugin-Ui-Activation": frontend.activation_id,
                "X-Plugin-Ui-Page": "user",
            },
            json={"instance": "mfaa:daily", "path": str(root)},
        )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["result"]["success"]
    stored = json.loads(user.Task.TaskSnapshot)
    assert data["result"]["importedTaskCount"] == len(stored["taskOrder"]) == 1
    assert (
        stored["globalOptions"]["Login"]
        == stored["taskOptions"]["Daily"]["Login"]
        == login
    )
    public = {"server": "A", "password": "", "legacy": ""}
    assert data["snapshot"]["taskOptions"]["Daily"]["Login"] == public
    assert data["snapshot"]["globalOptions"]["Login"] == public
    assert "mas-dpapi:" not in response.text
    assert sorted(data["maskedGlobalInputs"]["Login"]) == ["legacy", "password"]
    assert data["info"] == {}


def _check_market_metadata(archive):
    [path] = [p for p in archive.namelist() if p.endswith(".dist-info/METADATA")]
    info = BytesParser().parsebytes(archive.read(path))
    for item in info.get_all("Project-URL", []):
        _, url = item.split(",", 1)
        parsed = urlsplit(url.strip())
        assert parsed.scheme in {"https", "http"} and parsed.netloc


def test_wheel_contains_ui_and_locales(monkeypatch, tmp_path):
    if os.environ.get("GITHUB_ACTIONS") == "true":
        [wheel] = (SOURCE / "dist").glob("*.whl")
        assert not PACKAGE.is_relative_to(SOURCE / "src")
    else:
        from setuptools.build_meta import build_wheel

        root = tmp_path
        sources = root / "sources"
        sources.mkdir()
        for filename in (
            "pyproject.toml",
            "README.md",
            "LICENSE",
            "MANIFEST.in",
            "CHANGELOG.md",
        ):
            copy2(SOURCE / filename, sources)
        copytree(SOURCE / "src" / NAME, sources / "src" / NAME)
        with monkeypatch.context() as patch:
            patch.chdir(sources)
            wheel = root / build_wheel(str(root))
    with ZipFile(wheel) as archive:
        _check_market_metadata(archive)
        required = {
            f"{NAME}/ui/manifest.json",
            *(f"{NAME}/ui/{page}.js" for page in PAGES),
            *(f"{NAME}/ui/{page}.css" for page in PAGES),
            *(f"{NAME}/i18n/{locale}.json" for locale in LOCALES),
        }
        assets = {
            path.relative_to(PACKAGE.parent).as_posix()
            for folder in ("ui", "i18n")
            for path in (PACKAGE / folder).rglob("*")
            if path.is_file()
        }
        assert required <= assets <= set(archive.namelist())
        for path in assets:
            assert archive.read(path) == (PACKAGE.parent / path).read_bytes()
