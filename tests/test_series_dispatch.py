"""共享计划的代理倍率在下发前按账号区服校验。

共享计划按上游公开范围存 1~10，但外服仍使用旧倍率表（MaaCore 超过 6 直接判系列
非法）。这里覆盖三种组合：外服 + 超限值应跳过本轮理智任务并指名账号与计划，
官服 + 同一份计划应正常下发，外服 + 0/-1 哨兵值应原样透传。
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from maa_adapter import stages as stage_service
from maa_adapter.constants import MAA_TASKS
from maa_adapter.tasks.auto_proxy import AutoProxyTask

from app.core import Config


def _fake_plan(series: str, name: str = "共享计划"):
    fields = {
        "MedicineNumb": 0,
        "SeriesNumb": series,
        "Stage": "-",
        "Stage_1": "-",
        "Stage_2": "-",
        "Stage_3": "-",
    }
    plan = SimpleNamespace()
    plan.Info = SimpleNamespace(Name=name)
    plan.get_current_info = lambda key, server=None: fields[key]
    return plan


def _make_stub(series: str, server: str):
    stub = SimpleNamespace()
    stub.phase = "Routine"
    stub._non_sanity_retry = False
    stub._failed_sanity_tasks = set()
    stub._failed_extra_tasks = set()
    stub._stock_depot_completed = False
    stub._event_depot_completed = False
    stub._cultivate_auto_raise_injected = False
    stub._cultivate_progress_synced = False
    stub._infrast_plan_index = None
    stub._infrast_plan_count = 0
    stub.config_base = "shared"
    stub.cur_user_uid = "uid"
    stub.script_info = SimpleNamespace(script_id="sid")
    stub.task_dict = {task: task == "StartUp" for task in MAA_TASKS}
    stub.task_dict["Fight"] = True
    stub.task_dict["EventDepotMaintain"] = False
    stub.task_dict["DepotMaintain"] = False
    stub.cur_user_item = SimpleNamespace(name="日服账号")
    stub.task_info = SimpleNamespace(task_id="task")
    stub.cur_user_config = SimpleNamespace(
        Stage=SimpleNamespace(StageMode="plan-uid"),
        Info=SimpleNamespace(Server=server),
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
    # 真实提示方法里会发宿主通知，这里替换掉，只统计调用。
    stub._warn_series_over_limit = AsyncMock()
    return stub


def _fight_task(gui_new_set) -> dict | None:
    queue = gui_new_set["Configurations"]["Default"]["TaskQueue"]
    return next((task for task in queue if task.get("TaskType") == "Fight"), None)


@pytest.fixture
def no_stage_service(monkeypatch):
    monkeypatch.setattr(stage_service, "get_stage_info", AsyncMock(return_value={}))
    monkeypatch.setattr(stage_service, "get_stage", AsyncMock(return_value="{}"))


@pytest.fixture
def plan_registry(monkeypatch):
    """按 SeriesNumb 值注册计划，供 Config.PlanConfig[...] 取用。"""

    def install(series: str, name: str = "共享计划"):
        plan = _fake_plan(series, name)
        monkeypatch.setattr(Config, "PlanConfig", {"plan-uid": plan})
        return plan

    return install


async def _dispatch(stub):
    gui_new_set = {"Configurations": {"Default": {"TaskQueue": []}}, "Gui": {}}
    await AutoProxyTask._apply_maa_quick_config(stub, gui_new_set)
    return gui_new_set


@pytest.mark.asyncio
async def test_foreign_server_skips_over_limit_plan_series(
    no_stage_service, plan_registry
):
    """日服账号 + 7 倍共享计划：跳过本轮理智任务，指名账号与计划。"""

    plan_registry("7")
    stub = _make_stub("7", "YoStarJP")

    gui_new_set = await _dispatch(stub)

    assert stub.task_dict["Fight"] is False
    assert _fight_task(gui_new_set).get("Series") != 7
    args = stub._warn_series_over_limit.await_args
    assert args is not None
    series, limit, source = args.args
    assert (series, limit) == (7, 6)
    assert "日服账号" in source and "共享计划" in source


@pytest.mark.asyncio
async def test_official_server_dispatches_same_plan_series(
    no_stage_service, plan_registry
):
    """官服账号 + 同一份 7 倍共享计划：正常下发。"""

    plan_registry("7")
    stub = _make_stub("7", "Official")

    gui_new_set = await _dispatch(stub)

    assert stub.task_dict["Fight"] is True
    assert _fight_task(gui_new_set)["Series"] == 7
    stub._warn_series_over_limit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("series", ["0", "-1", "6"])
async def test_foreign_server_passes_through_legal_values(
    no_stage_service, plan_registry, series
):
    """外服 + 0/-1/6：不涉及超限，原样透传。"""

    plan_registry(series)
    stub = _make_stub(series, "YoStarJP")

    gui_new_set = await _dispatch(stub)

    assert stub.task_dict["Fight"] is True
    assert _fight_task(gui_new_set)["Series"] == int(series)
    stub._warn_series_over_limit.assert_not_awaited()


@pytest.mark.asyncio
async def test_over_limit_dispatch_never_writes_back(no_stage_service, plan_registry):
    """超限只影响本次下发：下发路径不调用任何保存接口。

    替身没有 saveConfig/update 之类的写入口，若将来在下发里加回写，
    这里会直接 AttributeError 而不是悄悄改掉共享计划。
    """

    plan_registry("7")
    stub = _make_stub("7", "YoStarJP")

    gui_new_set = await _dispatch(stub)

    assert stub.task_dict["Fight"] is False
    assert _fight_task(gui_new_set).get("Series") != 7
