from __future__ import annotations

from typing import Annotated

from auto_mas_core.host.config import (
    select,
)
from pydantic import Field

StageCode = Annotated[str, select(endpoint="/api/plugin/maa_adapter/stages/options")]


DepotQuotaNumb = Annotated[int | None, Field(ge=0, le=9999)]


# 保留账号和计划表原有的字符串存储格式：0 为 AUTO，-1 为不切换。
SeriesNumbValue = Annotated[str, Field(pattern=r"^(?:-1|0|[1-9][0-9]*)$")]
