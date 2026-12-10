"""验证 MAA 的宿主编辑块、原生面板产物和插件 API。"""

import json
from pathlib import Path
from shutil import copy2, copytree
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

import maa_adapter
from app.api import plugin_router
from app.api._config_editors import config_editor_context
from app.api.plan import router as plan_router
from app.api.scripts import router as scripts_router
from app.config import ConfigCollection, config_manager
from app.core import Config, Plugin
from app.core.i18n import I18nManager
from app.models.config import PluginRecord, PluginRegistryCollection
from app.plugin.calls import CallGate
from app.plugin.frontend import MountedFrontend
from app.plugin.http import HttpRegistry
from app.plugin.types import PluginState
from maa_adapter.config.plan import MaaPlanConfig
from maa_adapter.config.script import MaaConfig
from maa_adapter.plugin import Plugin as Adapter

NAME = "maa_adapter"
SOURCE = Path(__file__).resolve().parents[1]
PACKAGE = Path(maa_adapter.__file__).resolve().parent
LOCALES = ("zh-CN", "en-US", "ja-JP")


async def mount_frontend(monkeypatch, *routers):
    registry = PluginRegistryCollection.build()
    await registry.activate()
    record_id = registry.add(
        PluginRecord,
        payload={"info": {"plugin_name": NAME, "state": PluginState.ENABLED}},
    )
    await registry.commit()
    record = registry[record_id]
    record._plugin_cls = Adapter
    monkeypatch.setattr(Config, "plugin_registry", registry)
    monkeypatch.setattr(Plugin, "script_types", {record.uid: Adapter.decl})

    gate = CallGate()
    monkeypatch.setitem(Plugin._calls, record.uid, gate)
    frontend = MountedFrontend.load(PACKAGE, NAME, "MAA", "MaaPlanConfig", gate)
    assert frontend is not None
    assert frontend.diagnostics == []
    assert frontend.block_pages == frozenset()
    assert [
        (item.surface, item.scriptType, item.planType, item.page)
        for item in frontend.bindings
    ] == [
        ("script", "MAA", None, "script"),
        ("user", "MAA", None, "user"),
        ("extra", "MAA", None, "cultivation"),
        ("plan", None, "MaaPlanConfig", "plan"),
    ]
    app = FastAPI()
    app.include_router(plugin_router)
    for router in routers:
        app.include_router(router)
    http = HttpRegistry()
    monkeypatch.setattr(Plugin, "http", http)
    http.bind_app(app)
    http.mount(NAME, [], router=Adapter.api_router, frontend=frontend, gate=gate)
    return app, frontend


@pytest.mark.asyncio
async def test_built_panels_served_for_native_mount(monkeypatch):
    app, frontend = await mount_frontend(monkeypatch)
    root = f"/api/plugin/{NAME}/ui/{frontend.revision}"
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        for page in ("script", "user", "cultivation", "plan"):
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

    manager = I18nManager(Config.resource_path / "i18n")
    manager.set_package_roots({NAME: PACKAGE})
    for locale in LOCALES:
        messages, _ = await manager.get_messages(locale)
        labels = messages["plugins"][NAME]["panel"]["editor"]
        assert labels["IfCultivate"] and labels["pipeline"] and labels["plan"]
        ui_labels = messages["plugins"][NAME]["ui"]
        assert ui_labels["core"]["maaCopilot"]["pageTitle"]


@pytest.mark.asyncio
async def test_editor_blocks_and_scoped_routes(monkeypatch, isolated_app_paths):
    scripts = ConfigCollection.build([MaaConfig])
    plans = ConfigCollection.build([MaaPlanConfig])
    for collection in (scripts, plans):
        await collection.activate()

    monkeypatch.setattr(Config, "ScriptConfig", scripts)
    monkeypatch.setitem(config_manager._collections, "ScriptConfig", scripts)
    monkeypatch.setattr(Config, "PlanConfig", plans)
    monkeypatch.setitem(config_manager._collections, "PlanConfig", plans)
    app, frontend = await mount_frontend(monkeypatch, scripts_router, plan_router)

    await Adapter().pre_enable()
    script_uid, script = await Config.add_script("MAA")
    script_id = str(script_uid)
    script_ui = config_editor_context(script)
    assert script_ui.blocks is None
    assert script_ui.frontendSurfaces["script"] == frontend.surface_mount(
        name=NAME, page="script"
    )

    user_uid, user = await Config.add_user(script_id)
    user_id = str(user_uid)
    _, documents = await Config.get_user(script_id, user_id)
    ui = config_editor_context(user)
    assert ui.blocks is None
    assert ui.frontendSurfaces["user"] == frontend.surface_mount(name=NAME, page="user")
    assert ui.extraPages["cultivation"] == frontend.surface_mount(
        name=NAME, page="cultivation"
    )
    assert [(pool.key, pool.kind) for pool in ui.backupTargets] == [
        ("mas", "user"),
        ("native", "script"),
    ]
    assert any(
        hint["field"] == "edit_native" and hint["editable"]
        for hint in user._get_ui_hints()["action"]
    )
    task_hints = documents[user_id]["ui"]["hints"]["Task"]
    assert {"CultivateTargets", "DepotMaintainPlans", "EventDepotMaintainPlans"} <= {
        hint["field"] for hint in task_hints if hint["editable"]
    }
    for pool in ui.backupTargets:
        assert (await Config.list_config_backups(script_id, user_id, pool.key))[
            "items"
        ] == []

    plan_uid, plan = await Config.add_plan("MaaPlanConfig")
    plan_id = str(plan_uid)
    assert config_editor_context(plan).frontendSurfaces["plan"] == (
        frontend.surface_mount(name=NAME, page="plan")
    )

    headers = {
        "X-Plugin-Ui-Provider": NAME,
        "X-Plugin-Ui-Activation": frontend.activation_id,
        "X-Plugin-Ui-Page": "user",
    }
    ids = {"scriptId": script_id, "userId": user_id}
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        prefix = f"/api/plugin/{NAME}"
        for path in ("/api/scripts", prefix):
            result = await client.post(f"{path}/user/combox/infrastructure", json=ids)
            assert result.status_code == result.json()["code"] == 200
        context = await client.get(
            f"{prefix}/editor/user/{script_id}/{user_id}", headers=headers
        )
        assert context.json() == {
            "server": "Official",
            "quickConfig": True,
            "plans": [{"label": plan.Info.Name, "value": plan_id}],
        }

        user_save = await client.post(
            "/api/scripts/user/update",
            json={
                **ids,
                "data": {
                    "Stage": {"StageMode": plan_id},
                    "Task": {"IfCultivate": True},
                },
            },
            headers=headers,
        )
        assert user_save.status_code == user_save.json()["code"] == 200, user_save.text
        assert str(user.Stage.StageMode) == plan_id
        assert user.Task.IfCultivate is True

        plan_save = await client.post(
            "/api/plan/update",
            json={"planId": plan_id, "data": {"ALL": {"Stage": "CUSTOM-42"}}},
            headers={**headers, "X-Plugin-Ui-Page": "plan"},
        )
        assert plan_save.status_code == plan_save.json()["code"] == 200, plan_save.text
        stage = await client.get(
            f"{prefix}/editor/plan/{plan_id}/active?server=Official"
        )
        assert stage.json()["Stage"] == "CUSTOM-42"


@pytest.mark.asyncio
async def test_shared_config_backup_preserves_original_and_respects_script_lock(
    monkeypatch, isolated_app_paths
):
    monkeypatch.chdir(isolated_app_paths.work_path)
    scripts = ConfigCollection.build([MaaConfig])
    await scripts.activate()
    monkeypatch.setattr(Config, "ScriptConfig", scripts)
    monkeypatch.setitem(config_manager._collections, "ScriptConfig", scripts)
    app, _ = await mount_frontend(monkeypatch)
    await Adapter().pre_enable()
    script_id, script = await Config.add_script("MAA")
    user_id, account = await Config.add_user(str(script_id))
    account.Info.Base = "shared"
    await account.commit()
    directory = Config.data_path / str(script_id) / "Default" / "ConfigFile"
    directory.mkdir(parents=True)
    source = directory / "gui.new.json"
    original = '{"Update":{"VersionType":"Stable"}}'
    changed = '{"Update":{"VersionType":"Beta"}}'
    source.write_text(original, encoding="utf-8")
    context = {"scriptId": str(script_id), "userId": str(user_id), "target": "mas"}
    prefix = f"/api/plugin/{NAME}/backup"

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        saved = (await client.post(f"{prefix}/ensure", json=context)).json()
        assert saved["code"] == 200 and saved["created"], saved
        timestamp = saved["time"]
        listed = (await client.get(f"{prefix}/list", params=context)).json()
        assert timestamp in [item["time"] for item in listed["data"]]
        selected = {**context, "time": timestamp}
        preview = (await client.get(f"{prefix}/preview", params=selected)).json()
        assert preview["code"] == 200 and preview["data"]["fileCards"]

        refused = (
            await client.get(
                f"{prefix}/file", params={**selected, "path": "../outside.json"}
            )
        ).json()
        assert refused["code"] == 400

        source.write_text(changed, encoding="utf-8")
        ticket = await script.lock_s()
        try:
            blocked = (await client.post(f"{prefix}/restore", json=selected)).json()
            assert blocked["code"] != 200
            assert source.read_text(encoding="utf-8") == changed
        finally:
            await script.unlock(ticket)

        restored = (await client.post(f"{prefix}/restore", json=selected)).json()
        assert restored["code"] == 200, restored
        assert json.loads(source.read_text(encoding="utf-8")) == json.loads(original)


def test_wheel_contains_ui_and_locales(monkeypatch):
    from setuptools.build_meta import build_wheel

    with TemporaryDirectory() as directory:
        root = Path(directory)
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
            required = {
                *(
                    f"{NAME}/ui/{entry}"
                    for entry in (
                        "manifest.json",
                        "script.js",
                        "script.css",
                        "user.js",
                        "user.css",
                        "cultivation.js",
                        "cultivation.css",
                        "plan.js",
                        "plan.css",
                    )
                ),
                *(
                    f"{NAME}/i18n/{filename}"
                    for filename in ("zh_CN.json", "en.json", "ja.json")
                ),
            }
            assets = {
                path.relative_to(sources / "src").as_posix()
                for folder in ("ui", "i18n")
                for path in (sources / "src" / NAME / folder).rglob("*")
                if path.is_file()
            }
            assert required <= assets <= set(archive.namelist())
            for path in assets:
                assert archive.read(path) == (sources / "src" / path).read_bytes()
