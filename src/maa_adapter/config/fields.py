from __future__ import annotations

from typing import Annotated

from auto_mas_core.host.config import (
    select,
)
from pydantic import AfterValidator, Field

StageCode = Annotated[str, select(endpoint="/api/plugin/maa_adapter/stages/options")]


DepotQuotaNumb = Annotated[int | None, Field(ge=0, le=9999)]


def max_series(server: str = "Official") -> int:
    # shortcut: 按 MAA 当前各服上限校验，等 MAA 提供倍率能力查询后移除固定规则。
    return 10 if server in {"Official", "Bilibili"} else 6


def _validate_series_value(value: str) -> str:
    series = int(value)
    if str(series) != value or not -1 <= series <= max_series():
        raise ValueError(f"代理倍率必须是 -1 到 {max_series()} 的整数")
    return value


# 保留账号和计划表原有的字符串存储格式：0 为 AUTO，-1 为不切换。
SeriesNumbValue = Annotated[str, AfterValidator(_validate_series_value)]


def validate_series_for_server(value: str, server: str, *, source: str) -> None:
    limit = max_series(server)
    if int(value) > limit:
        raise ValueError(
            f"{source}的代理倍率 {value} 超过当前区服上限 {limit}，请调整倍率"
        )
