from __future__ import annotations

from typing import Annotated, Literal

from auto_mas_core.host.config import (
    select,
)
from pydantic import Field

StageCode = Annotated[str, select(endpoint="/api/plugin/maa_adapter/stages/options")]


DepotQuotaNumb = Annotated[int | None, Field(ge=0, le=9999)]


# MAA 代理倍率（旧称连战次数）：0 为自动识别、-1 为不切换，正数为固定倍率。
# 7~10 见新版 MAA 的代理倍率列表；旧版资源仍只接受 1~6（由 MAA 侧判定），
# MAS 照上游公开范围下发，不在本地按区服截断。
SeriesNumbValue = Literal["0", "10", "9", "8", "7", "6", "5", "4", "3", "2", "1", "-1"]
