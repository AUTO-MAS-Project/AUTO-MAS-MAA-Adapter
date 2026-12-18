"""真实配置、运行树和调度入口；仅替换 MAA 进程与模拟器边界。"""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from app.core import Config
from app.models.config.plugin_emulator import EmulatorDeviceEntry
from app.models.task import TaskMode
from maa_runtime import dispatch
from maa_runtime import runtime as runtime


@pytest.mark.asyncio
async def test_account_configuration_directory_follows_maa_source(runtime):
    user, script = runtime.user, runtime.script
    assert Path(user.info.config_path) == runtime.install / "config"

    script.info.path = None
    await script.commit()
    assert user.info.config_path == ""

    user.info.mode = "shared"
    await user.commit()
    assert Path(user.info.config_path) == (
        Config.data_path / str(script.uid) / "Default" / "ConfigFile"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", [TaskMode.SCRIPT_CONFIG, TaskMode.SCRIPT_VIEW])
@pytest.mark.parametrize("account", [True, False])
async def test_session_uses_real_dispatch_and_preserves_native_config(
    runtime, mode, account, monkeypatch
):
    """验证配置与查看会话经过真实 L2 至 L4 调度，并在结束后保留原安装的原生配置。"""
    runtime.user.info.enabled = False
    runtime.user.info.remained_day = 0
    await runtime.user.commit()
    shared = Config.data_path / str(runtime.sid) / "Default" / "ConfigFile"
    shared.mkdir(parents=True, exist_ok=True)
    (shared / "origin.txt").write_text("shared", encoding="utf-8")
    marker = runtime.install / "config" / "origin.txt"
    open_process = runtime.process.open_process

    async def check_source(process, *args, **kwargs):
        if account:
            assert not marker.exists()
        else:
            assert marker.read_text("utf-8") == "shared"
        await open_process(process, *args, **kwargs)

    monkeypatch.setattr(runtime.process, "open_process", check_source)
    execution = await dispatch(runtime, mode, account=account)
    await asyncio.wait_for(execution.accomplish.wait(), timeout=10)
    assert execution.error is None
    assert execution.task_info.info.status == "success", [
        (x.info.status, x.current.log) for x in execution.task_info.scripts.values()
    ]
    runtime.emulator.open.assert_not_awaited()
    runtime.emulator.close.assert_not_awaited()
    assert len(runtime.opened) == 1
    assert not marker.exists()
    assert not runtime.script.is_locked
    assert not runtime.user.is_locked
    assert {
        name: (runtime.install / "config" / name).read_bytes()
        for name in runtime.original
    } == runtime.original


@pytest.mark.asyncio
@pytest.mark.parametrize("account_lease", [False, True], ids=["main", "clone-snapshot"])
@pytest.mark.parametrize(
    ("source", "archive"),
    [
        ("shared", "missing"),
        ("shared", "file"),
        ("shared", "directory"),
        ("native", "missing"),
    ],
)
async def test_auto_proxy_checks_shared_source_on_selected_account(
    runtime, monkeypatch, account_lease, source, archive
):
    """主桌面与分身形状的账号租约同样验来源；缺共享存档时不进入更新或代理。"""
    from auto_mas_core import UserExpander

    from maa_adapter.tasks.manager import MaaManager

    runtime.user.info.mode = source
    await runtime.user.commit()
    shared = Path.cwd() / "data" / str(runtime.sid) / "Default" / "ConfigFile"
    if archive == "directory":
        shared.mkdir(parents=True)
    elif archive == "file":
        shared.parent.mkdir(parents=True)
        shared.touch()
    seen = []

    @asynccontextmanager
    async def account_scope(user):
        seen.append(user.info.user_id)
        assert user.info.user_id == str(runtime.user_id)
        yield runtime.user

    if account_lease:
        construct = runtime.manager.plugin_expander

        def construct_with_lease(*args, **kwargs):
            expander = construct(*args, **kwargs)
            expander.account_scope = account_scope
            return expander

        monkeypatch.setattr(runtime.manager, "plugin_expander", construct_with_lease)
    game_update = AsyncMock()
    software_update = AsyncMock()
    monkeypatch.setattr(MaaManager, "update_game_before_run", game_update)
    monkeypatch.setattr(MaaManager, "_prepare_software_update_once", software_update)

    async def run_worker(child):
        assert runtime.user.is_locked
        await child.user_info.set_state(status="完成")

    run = AsyncMock(side_effect=run_worker)
    monkeypatch.setattr(UserExpander, "spawn", run)
    execution = await dispatch(runtime, TaskMode.AUTO_PROXY)
    await asyncio.wait_for(execution.accomplish.wait(), timeout=10)
    user = execution.task_info.script_list[0].user_list[0]

    if source == "shared" and archive != "directory":
        assert user.status == "异常"
        assert (
            list(user.logs.values())[-1].status == "未完成 MAA 全局设置, 请先设置 MAA！"
        )
        game_update.assert_not_awaited()
        software_update.assert_not_awaited()
        run.assert_not_awaited()
    else:
        assert user.status == "完成"
        game_update.assert_awaited_once()
        software_update.assert_awaited_once()
        run.assert_awaited_once()
    assert seen == ([str(runtime.user_id)] if account_lease else [])
    assert not runtime.user.is_locked


@pytest.mark.asyncio
async def test_auto_proxy_requires_host_emulator(runtime):
    runtime.script.game.game_id = "-"
    await runtime.script.commit()
    execution = await dispatch(runtime, TaskMode.AUTO_PROXY)
    await asyncio.wait_for(execution.accomplish.wait(), timeout=10)
    assert execution.task_info.info.status == "error"
    runtime.emulator.open.assert_not_awaited()
    assert not runtime.opened


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "outcome, check_game_update, transition, failure_replay_enabled",
    [
        ("success", False, "ExitEmulator", True),
        ("error", False, "ExitEmulator", True),
        ("error", False, "ExitEmulator", False),
        ("cancelled", False, "ExitEmulator", True),
        ("success", True, "NoAction", True),
        ("success", True, "ExitGame", True),
    ],
)
async def test_auto_proxy_through_real_dispatch(
    runtime, monkeypatch, outcome, check_game_update, transition, failure_replay_enabled
):
    """使用受控日志驱动自动代理成功、异常或取消结果，验证真实调度及原生配置恢复。"""
    from app.core import Publisher
    from app.core.ws import protocol
    from app.models.emulator import DeviceStatus
    from app.utils.common.game_update import GameUpdateResult

    import maa_adapter.tasks.auto_proxy as auto_module
    import maa_adapter.tasks.manager as manager_module

    replay = AsyncMock(
        return_value=SimpleNamespace(
            path=runtime.install / "example.mp4", archive_mode="copy"
        )
    )
    lookup = auto_module.Plugin.services.get
    monkeypatch.setattr(
        auto_module.Plugin.services,
        "get",
        lambda name, *args: (
            replay if name == "obs.save_replay" else lookup(name, *args)
        ),
    )

    screenshot = runtime.install / "failure.png"
    if outcome == "error":
        monkeypatch.setattr(
            auto_module.AutoProxyTask,
            "_capture_failure_shot",
            AsyncMock(return_value=screenshot),
        )
        monkeypatch.setattr(
            auto_module, "prepare_screenshot_images", AsyncMock(return_value=[])
        )

    startup_logs = []
    maa_start_logs = []
    monitor_ready_logs = []
    assert runtime.script.run.failure_replay_enabled is False
    runtime.script.run.failure_replay_enabled = failure_replay_enabled
    runtime.script.run.if_check_game_update = check_game_update
    runtime.script.run.task_transition_method = transition
    count = 1
    if outcome == "success":
        # 第二个旧账号曾独立选择其他实例，三种切换方式都必须使用托管实例。
        game = Config.GameConfig[runtime.script.game.game_id]
        other = game.devices.add(EmulatorDeviceEntry, payload={"info": {"index": "1"}})
        await game.devices.commit()
        runtime.script.users.add(
            type(runtime.user),
            payload={
                "game": {"game_id": str(game.uid), "device_id": str(other)},
                "info": {
                    "name": "second",
                    "mode": "native",
                    "enabled": True,
                    "if_quick_config": False,
                },
            },
        )
        await runtime.script.users.commit()
        count = 2
    runtime.emulator.getStatus = AsyncMock(return_value=DeviceStatus.OFFLINE)
    monkeypatch.setattr(
        manager_module,
        "ensure_game_updated",
        AsyncMock(
            return_value=GameUpdateResult(status="UpToDate", message="Game up to date")
        ),
    )

    async def open_emulator(*args, **kwargs):
        """在模拟器启动边界保存当前可见日志，核对启动提示已先于设备等待推送。"""
        snapshot = runtime.manager.get_runtime_snapshot().tasks[0]
        pushed = [
            call.kwargs["data"].log
            for call in Publisher.send.await_args_list
            if call.kwargs["type"] == protocol.TASK_LOG_UPDATED
        ]
        startup_logs.append((snapshot.log, pushed[-1] if pushed else None))
        await asyncio.sleep(0)
        startup_logs.append(
            (
                runtime.manager.get_runtime_snapshot().tasks[0].log,
                pushed[-1] if pushed else None,
            )
        )
        return SimpleNamespace(adb_address="127.0.0.1:5555")

    runtime.emulator.open.side_effect = open_emulator

    replay_at_stop = []

    class Process(runtime.process):
        async def kill(self):
            # set_maa 在启动前也会清理残留进程，只检查本次启动后的停止。
            if runtime.started.is_set():
                replay_at_stop.append(replay.await_count)
            await super().kill()

        async def open_process(self, executable, *args, **kwargs):
            """记录 MAA 启动入口的正文，确认模拟器提示保留到真正启动 MAA。"""
            maa_start_logs.append(runtime.manager.get_runtime_snapshot().tasks[0].log)
            await super().open_process(executable, *args, **kwargs)

        async def is_running(self):
            """报告模拟 MAA 进程正在运行，允许自动代理进入日志观察流程。"""
            return True

    monkeypatch.setattr(auto_module, "ProcessManager", Process)

    class Monitor:
        def __init__(self, interval, fmt, callback, **kwargs):
            """保存来源日志回调，供测试注入本次运行结果。"""
            self.callback = callback

        async def start_monitor_file(self, *args, **kwargs):
            """标记自动代理已启动，并向实际日志回调注入当前场景的 MAA 输出。"""
            runtime.started.set()
            monitor_ready_logs.append(
                runtime.manager.get_runtime_snapshot().tasks[0].log
            )
            line = {
                "success": "任务已全部完成！",
                "error": "未选择任务",
                "cancelled": "正在执行任务",
            }[outcome]
            await self.callback([line], datetime.now().astimezone())

        async def stop(self):
            """提供测试日志观察器的空停止入口，保持正常收尾协议。"""

    monkeypatch.setattr(auto_module, "LogMonitor", Monitor)
    runtime.script.run.run_times_limit = 1
    await runtime.script.commit()
    execution = await dispatch(runtime, TaskMode.AUTO_PROXY)
    if outcome == "cancelled":
        await asyncio.wait_for(runtime.started.wait(), timeout=10)
        await execution.stop()
    await asyncio.wait_for(execution.accomplish.wait(), timeout=10)
    assert execution.error is None
    assert execution.task_info.info.status == outcome, [
        (
            x.info.status,
            x.current.log,
            [(u.info.status, u.info.result) for u in x.users.values()],
        )
        for x in execution.task_info.scripts.values()
    ]
    starts = count + int(check_game_update)
    assert runtime.emulator.open.await_count == starts
    assert {call.args[0] for call in runtime.emulator.open.await_args_list} == {
        runtime.script.game.device_id
    }
    assert startup_logs == [("正在启动模拟器\n", "正在启动模拟器\n")] * (2 * starts)
    assert maa_start_logs == ["正在启动模拟器\n"] * count
    assert monitor_ready_logs == [""] * count
    native_log = {
        "success": "任务已全部完成！",
        "error": "未选择任务",
        "cancelled": "正在执行任务",
    }[outcome]
    assert any(
        call.kwargs["type"] == protocol.TASK_LOG_UPDATED
        and call.kwargs["data"].log == native_log
        for call in Publisher.send.await_args_list
    )
    assert runtime.emulator.close.await_count == (
        count if transition == "ExitEmulator" else 1
    )
    assert not runtime.script.is_locked
    assert not runtime.user.is_locked
    assert runtime.user.data.proxy_times == (1 if outcome == "success" else 0)
    assert runtime.record_history.await_count == count
    if outcome == "error":
        image, *videos = runtime.record_history.await_args.args[0].attachments
        assert (image.role, image.path, image.archive_mode) == (
            "failure_screenshot",
            screenshot,
            "copy",
        )
        if failure_replay_enabled:
            replay.assert_awaited_once_with()
            assert replay_at_stop[0] == 1
            (video,) = videos
            assert (video.kind, video.role, video.path, video.archive_mode) == (
                "video",
                "failure_replay",
                replay.return_value.path,
                "copy",
            )
        else:
            replay.assert_not_awaited()
            assert not videos
    else:
        replay.assert_not_awaited()
    assert all(
        call.args[0].status == outcome
        for call in runtime.record_history.await_args_list
    )
    assert {
        name: (runtime.install / "config" / name).read_bytes()
        for name in runtime.original
    } == runtime.original


@pytest.mark.asyncio
async def test_maintenance_skips_without_opening_device(runtime, monkeypatch):
    """验证处于维护时段的账号直接跳过，不打开模拟器且任务结束后释放配置锁。"""
    from app.core import GameMaintenance

    monkeypatch.setattr(
        GameMaintenance,
        "get_active",
        AsyncMock(return_value=SimpleNamespace(reason="维护中")),
    )
    execution = await dispatch(runtime, TaskMode.AUTO_PROXY)
    await asyncio.wait_for(execution.accomplish.wait(), timeout=10)
    assert execution.task_info.info.status == "success"
    script = next(iter(execution.task_info.scripts.values()))
    assert script.info.status == "跳过"
    assert next(iter(script.users.values())).info.status == "跳过"
    runtime.emulator.open.assert_not_awaited()
    assert not runtime.script.is_locked


@pytest.mark.asyncio
async def test_migrated_maa_keeps_native_notification_policy(runtime):
    """统一后的 notify 分组直接控制用户统计通知。"""
    from app.core.notify.manager import NotificationManager

    runtime.user.notify.enabled = True
    runtime.user.notify.if_send_statistic = True
    await runtime.user.commit()
    assert runtime.user.notify.enabled
    notify = NotificationManager()
    assert len(notify.user_statistic_targets(runtime.user)) == 1
    runtime.user.notify.enabled = False
    await runtime.user.commit()
    assert notify.user_statistic_targets(runtime.user) == []


@pytest.mark.asyncio
async def test_optional_replay_faults_do_not_replace_task_result(monkeypatch):
    import maa_adapter.tasks.auto_proxy as auto

    monkeypatch.setattr(auto.Plugin.services, "get", lambda name: None)
    assert await auto._failure_replay() is None
    save = AsyncMock(
        side_effect=[TimeoutError(), RuntimeError("disabled"), asyncio.CancelledError()]
    )
    monkeypatch.setattr(auto.Plugin.services, "get", lambda name: save)
    assert await auto._failure_replay() is None
    assert await auto._failure_replay() is None
    with pytest.raises(asyncio.CancelledError):
        await auto._failure_replay()
