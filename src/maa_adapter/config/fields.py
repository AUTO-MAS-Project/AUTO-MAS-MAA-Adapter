from __future__ import annotations

from typing import Annotated, Literal

from auto_mas_core.host.config import (
    select,
)
from pydantic import Field

StageCode = Annotated[str, select(endpoint="/api/plugin/maa_adapter/stages/options")]


DepotQuotaNumb = Annotated[int | None, Field(ge=0, le=9999)]


# MAA 代理倍率（旧称连战次数）：0 为自动识别、-1 为不切换，正数为固定倍率。
# 配置层照上游公开范围（1~10）开放，账号与共享计划都能保存；
# 旧倍率表资源实际只支持到 6，由下发前的资源探测拦截（见 auto_proxy 的倍率上限）。
SeriesNumbValue = Literal["0", "10", "9", "8", "7", "6", "5", "4", "3", "2", "1", "-1"]
