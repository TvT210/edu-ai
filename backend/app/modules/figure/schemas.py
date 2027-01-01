"""复合图接口的请求 / 响应结构（对应 docs/structured/figure-spec.json）。

这里只做**结构**校验：字段类型、形状、取值范围。
语义校验（表达式能不能解析、坐标在不在视窗内）由 `engine.validate_figure` 负责。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

FigureKind = Literal["coordinate", "geometry", "hybrid"]
FigureMode = Literal["auto", "coordinate", "geometry"]


class AxisRangeModel(BaseModel):
    """一条坐标轴的区间。"""

    min: float = -10.0
    max: float = 10.0
    label: str = ""
    ticks: float | None = None


class AxesModel(BaseModel):
    """坐标系：x/y 区间 + 网格、原点、单位。"""

    x: AxisRangeModel | None = None
    y: AxisRangeModel | None = None
    grid: bool = True
    origin: bool = True
    unit_x: float = 1.0
    unit_y: float = 1.0


class FigureParamModel(BaseModel):
    """可动函数图的一个参数。"""

    name: str = Field(min_length=1, max_length=32)
    value: float = 0.0
    min: float = -10.0
    max: float = 10.0
    step: float = 1.0
    unit: str = ""
    label: str = ""


class FigureFunctionModel(BaseModel):
    """一条函数：表达式 + 样式 + 可选的可动参数。"""

    id: str = "f1"
    expr: str = ""
    label: str = ""
    style: str = "solid"
    token: str = "primary"
    visible: bool = True
    domain: list[float] | None = None
    params: list[FigureParamModel] = Field(default_factory=list)


class FigurePointModel(BaseModel):
    """一个点（数学坐标）。"""

    id: str = ""
    x: float = 0.0
    y: float = 0.0
    label: str = ""
    token: str = "accent"
    kind: str = "point"


class FigureSegmentModel(BaseModel):
    """一条线段。"""

    id: str = ""
    from_: list[float] = Field(default_factory=lambda: [0.0, 0.0], alias="from")
    to: list[float] = Field(default_factory=lambda: [0.0, 0.0])
    label: str = ""
    token: str = "info"

    model_config = {"populate_by_name": True}


class FigurePolygonModel(BaseModel):
    """一个多边形（顶点按顺序）。"""

    id: str = ""
    points: list[list[float]] = Field(default_factory=list)
    label: str = ""
    token: str = "warning"


class FigureCircleModel(BaseModel):
    """一个圆。"""

    id: str = ""
    center: list[float] = Field(default_factory=lambda: [0.0, 0.0])
    radius: float = 0.0
    label: str = ""
    token: str = "danger"


class FigureAnnotationModel(BaseModel):
    """一条文字标注。"""

    id: str = ""
    text: str = ""
    x: float = 0.0
    y: float = 0.0
    anchor: str = "ne"
    token: str = "muted"


class FigureMarkModel(BaseModel):
    """一个几何标记（如直角标记）。"""

    id: str = ""
    x: float = 0.0
    y: float = 0.0
    kind: str = "right_angle"
    size: float = 0.4


class FigureRequest(BaseModel):
    """`POST /tools/figure` 的请求体：一份图形规格（外加 `validate` 开关）。"""

    kind: FigureKind = "coordinate"
    title: str = ""
    axes: AxesModel | None = None
    functions: list[FigureFunctionModel] = Field(default_factory=list)
    points: list[FigurePointModel] = Field(default_factory=list)
    segments: list[FigureSegmentModel] = Field(default_factory=list)
    polygons: list[FigurePolygonModel] = Field(default_factory=list)
    circles: list[FigureCircleModel] = Field(default_factory=list)
    annotations: list[FigureAnnotationModel] = Field(default_factory=list)
    marks: list[FigureMarkModel] = Field(default_factory=list)
    # 字段名避开 pydantic 的 validate：对外仍然用 "validate" 这个键
    validate_spec: bool = Field(default=True, alias="validate", description="是否先过确定性校验")

    model_config = {"populate_by_name": True}

    def to_spec(self) -> dict:
        """转成引擎用的规格字典（去掉 `validate` 开关）。"""

        data = self.model_dump(exclude_none=True, exclude={"validate_spec"}, by_alias=True)
        return data


class FigureFromTextRequest(BaseModel):
    """`POST /tools/figure/from-text` 的请求体。"""

    text: str = Field(min_length=1, max_length=4000, description="题干文本")
    subject: str = Field(default="", max_length=32)
    figure_mode: FigureMode = "auto"


class FigureIntentModel(BaseModel):
    """模型给出的图形意图（还没算过，交给引擎算）。"""

    kind: FigureKind = "coordinate"
    title: str = ""
    axes: AxesModel | None = None
    functions: list[FigureFunctionModel] = Field(default_factory=list)
    points: list[FigurePointModel] = Field(default_factory=list)
    segments: list[FigureSegmentModel] = Field(default_factory=list)
    polygons: list[FigurePolygonModel] = Field(default_factory=list)
    circles: list[FigureCircleModel] = Field(default_factory=list)
    annotations: list[FigureAnnotationModel] = Field(default_factory=list)
    marks: list[FigureMarkModel] = Field(default_factory=list)

    def to_spec(self) -> dict:
        return self.model_dump(exclude_none=True, by_alias=True)


#: 给模型的结构化输出 schema（手写扁平版，避免 $defs 让小模型看不懂）。
FIGURE_INTENT_SCHEMA: dict = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "kind": {"type": "string", "enum": ["coordinate", "geometry", "hybrid"]},
        "title": {"type": "string"},
        "axes": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "x": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "min": {"type": "number"},
                        "max": {"type": "number"},
                        "label": {"type": "string"},
                    },
                },
                "y": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "min": {"type": "number"},
                        "max": {"type": "number"},
                        "label": {"type": "string"},
                    },
                },
            },
        },
        "functions": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string"},
                    "expr": {"type": "string"},
                    "label": {"type": "string"},
                    "token": {
                        "type": "string",
                        "enum": [
                            "primary",
                            "accent",
                            "success",
                            "warning",
                            "danger",
                            "info",
                            "muted",
                        ],
                    },
                    "domain": {"type": "array", "items": {"type": "number"}},
                },
            },
        },
        "points": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string"},
                    "x": {"type": "number"},
                    "y": {"type": "number"},
                    "label": {"type": "string"},
                },
            },
        },
        "polygons": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string"},
                    "points": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}},
                    "label": {"type": "string"},
                },
            },
        },
        "circles": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string"},
                    "center": {"type": "array", "items": {"type": "number"}},
                    "radius": {"type": "number"},
                    "label": {"type": "string"},
                },
            },
        },
    },
    "required": ["kind"],
}
