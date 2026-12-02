"""代理倍率上限按 MAA 任务表判定：旧表带标记只支持 6，新表支持 10。"""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from maa_adapter import stages as stage_service
from maa_adapter.constants import MAA_TASKS
from maa_adapter.native.config import (
    MAA_SERIES_OLD_METHOD_FLAG,
    maa_series_multiplier_limit,
)
from maa_adapter.tasks.auto_proxy import AutoProxyTask

OLD_MARKER = {MAA_SERIES_OLD_METHOD_FLAG: {"Doc": "旧倍率表标记"}}


def _write_tasks(root, tasks):
    path = root / "resource" / "tasks"
    path.mkdir(parents=True)
    for name, content in tasks.items():
        (path / name).write_text(json.dumps(content), encoding="utf-8")


def test_new_resource_allows_up_to_10(tmp_path):
    _write_tasks(tmp_path, {"fight.json": {"StartUp": {}}})

    assert maa_series_multiplier_limit(tmp_path) == 10


def test_old_resource_is_limited_to_6(tmp_path):
    _write_tasks(tmp_path, {"a.json": {"StartUp": {}}, "b.json": OLD_MARKER})

    assert maa_series_multiplier_limit(tmp_path) == 6


def test_legacy_single_tasks_file_is_read_when_no_tasks_dir(tmp_path):
    resource = tmp_path / "resource"
    resource.mkdir()
    (resource / "tasks.json").write_text(json.dumps(OLD_MARKER), encoding="utf-8")

    assert maa_series_multiplier_limit(tmp_path) == 6


def test_tasks_dir_wins_over_legacy_single_file(tmp_path):
    """与 MaaCore 一致：有 tasks/ 目录时不再读旧的单文件。"""

    _write_tasks(tmp_path, {"fight.json": {"StartUp": {}}})
    (tmp_path / "resource" / "tasks.json").write_text(
        json.dumps(OLD_MARKER), encoding="utf-8"
    )

    assert maa_series_multiplier_limit(tmp_path) == 10


def test_missing_resource_is_unknown(tmp_path):
    assert maa_series_multiplier_limit(tmp_path) is None


def test_broken_task_file_is_skipped(tmp_path):
    """损坏的任务表跳过，剩余文件仍能判定；全坏时视为无法确认。"""

    _write_tasks(tmp_path, {"good.json": {"StartUp": {}}})
    (tmp_path / "resource" / "tasks" / "broken.json").write_text("{", encoding="utf-8")

    assert maa_series_multiplier_limit(tmp_path) == 10


def test_nested_task_directory_is_scanned(tmp_path):
    """与 MaaCore 的 recursive_directory_iterator 一致：子目录里的任务表也要算。"""

    nested = tmp_path / "resource" / "tasks" / "Stages"
    nested.mkdir(parents=True)
    (nested / "fight.json").write_text(json.dumps(OLD_MARKER), encoding="utf-8")

    assert maa_series_multiplier_limit(tmp_path) == 6


def test_task_skips_probe_for_values_within_old_limit(tmp_path):
    """6 及以下任何资源都接受，不必读任务表。"""

    task = SimpleNamespace(maa_root_path=tmp_path)

    assert AutoProxyTask._maa_series_limit(task, 6) is None
    assert AutoProxyTask._maa_series_limit(task, 0) is None
    assert AutoProxyTask._maa_series_limit(task, -1) is None


def test_task_returns_unknown_when_root_missing():
    """没有 MAA 安装目录时视为无法确认，不误拦。"""

    task = SimpleNamespace(maa_root_path=None)

    assert AutoProxyTask._maa_series_limit(task, 10) is None


def test_task_probes_limit_for_high_values(tmp_path):
    _write_tasks(tmp_path, {"fight.json": {"StartUp": {}}})
    task = SimpleNamespace(maa_root_path=tmp_path)

    assert AutoProxyTask._maa_series_limit(task, 7) == 10


def _make_quick_config_stub(maa_root, series: str):
    """最小可运行的下发上下文：只保留 _apply_maa_quick_config 真正读取的字段。"""

    stub = SimpleNamespace()
    stub.maa_root_path = maa_root
    stub.phase = "Routine"
    stub._non_sanity_retry = False
    stub._failed_sanity_tasks = set()
    stub._missing_task_source_warned = set()
    stub._stock_depot_completed = False
    stub._event_depot_completed = False
    stub._cultivate_auto_raise_injected = False
    stub._cultivate_progress_synced = False
    stub._infrast_plan_index = None
    stub._infrast_plan_count = 0
    stub.config_base = "independent"
    stub.task_dict = {task: task == "StartUp" for task in MAA_TASKS}
    stub.task_dict["Fight"] = True
    stub.task_dict["EventDepotMaintain"] = False
    stub.cur_user_item = SimpleNamespace(name="acct")
    stub.task_info = SimpleNamespace(task_id="task")
    stub.cur_user_config = SimpleNamespace(
        Stage=SimpleNamespace(
            StageMode="Fixed",
            SeriesNumb=series,
            Stage="-",
            Stage_1="-",
            Stage_2="-",
            Stage_3="-",
            MedicineNumb=0,
        ),
        Info=SimpleNamespace(Server="Official"),
        Task=SimpleNamespace(
            IfDepotMaintain=False,
            IfEventDepotMaintain=False,
            InfrastMode="Normal",
            CultivateMedicineNumb=0,
            CultivateStoneNumb=0,
            CultivateSklandAccount="",
            CultivateSklandUid="",
            CultivateSkipDuringActivity=False,
            CultivateSkipDuringResourceCollection=False,
        ),
    )
    stub._prepare_cultivate_injection = AsyncMock(return_value=(None, False, None))
    stub._prepare_auto_cultivate_injection = AsyncMock(return_value=None)
    stub._warn_missing_task_source = AsyncMock()
    stub._warn_series_over_limit = AsyncMock()
    stub._series_source_label = lambda: "账号配置"
    stub._maa_series_limit = lambda value: AutoProxyTask._maa_series_limit(stub, value)
    return stub


def _fight_task(gui_new_set) -> dict | None:
    queue = gui_new_set["Configurations"]["Default"]["TaskQueue"]
    return next((task for task in queue if task.get("TaskType") == "Fight"), None)


@pytest.mark.asyncio
async def test_high_series_dispatched_when_resource_supports_it(tmp_path, monkeypatch):
    """新倍率表：同一份 7 倍配置正常写进理智任务。"""

    _write_tasks(tmp_path, {"fight.json": {"StartUp": {}}})
    monkeypatch.setattr(stage_service, "get_stage_info", AsyncMock(return_value={}))
    monkeypatch.setattr(stage_service, "get_stage", AsyncMock(return_value="{}"))
    stub = _make_quick_config_stub(tmp_path, "7")
    gui_new_set = {"Configurations": {"Default": {"TaskQueue": []}}, "Gui": {}}

    await AutoProxyTask._apply_maa_quick_config(stub, gui_new_set)

    assert stub.task_dict["Fight"] is True
    assert _fight_task(gui_new_set)["Series"] == 7
    stub._warn_series_over_limit.assert_not_awaited()


@pytest.mark.asyncio
async def test_high_series_skipped_with_notice_on_old_resource(tmp_path, monkeypatch):
    """旧倍率表：不下发 7，跳过理智任务并提示；不篡改用户的选择。"""

    _write_tasks(tmp_path, {"fight.json": OLD_MARKER})
    monkeypatch.setattr(stage_service, "get_stage_info", AsyncMock(return_value={}))
    monkeypatch.setattr(stage_service, "get_stage", AsyncMock(return_value="{}"))
    stub = _make_quick_config_stub(tmp_path, "7")
    gui_new_set = {"Configurations": {"Default": {"TaskQueue": []}}, "Gui": {}}

    await AutoProxyTask._apply_maa_quick_config(stub, gui_new_set)

    assert stub.task_dict["Fight"] is False
    assert _fight_task(gui_new_set).get("Series") != 7
    stub._warn_series_over_limit.assert_awaited_once_with(7, 6)
    assert stub.cur_user_config.Stage.SeriesNumb == "7"
