"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { Compass, LineChart, Plus, Shapes, X } from "lucide-react";

import { FunctionGraphView } from "@/components/domain/tools/FunctionGraphView";
import { GeometryFigureView } from "@/components/domain/tools/GeometryFigureView";
import { ParamSliders } from "@/components/domain/tools/ParamSliders";
import {
  buildGraphRequest,
  withParamValue,
} from "@/components/domain/tools/graphMath";
import { AppShell } from "@/components/domain/shell/AppShell";
import {
  Badge,
  Button,
  Card,
  CardSkeleton,
  Chip,
  EmptyState,
  ErrorState,
  Field,
  Segmented,
  TextInput,
} from "@/components/ui";
import { api } from "@/lib/api";
import type { GeometrySpecOut, GraphSpecOut, ParamOut } from "@/lib/types";

const DEFAULT_EXPR = "x**2 - 3*x + 2";

const PRESETS: { label: string; expr: string }[] = [
  { label: "二次函数", expr: "x**2 - 3*x + 2" },
  { label: "一次函数", expr: "2*x + 1" },
  { label: "反比例函数", expr: "4/x" },
  { label: "正弦函数", expr: "sin(x)" },
];

type GeoKind = "triangle" | "circle" | "angle";

const GEO_OPTIONS: { value: GeoKind; label: string }[] = [
  { value: "triangle", label: "三角形" },
  { value: "circle", label: "圆" },
  { value: "angle", label: "角" },
];

/**
 * 函数图 / 可动函数图 / 几何示意图。
 *
 * 前端只做"渲染 + 参数联动"：曲线采样、关键点、几何图形都由服务端算好，
 * 这里不重复实现任何计算逻辑（契约 §5：前端只渲染不计算）。
 */
export default function FunctionGraphPage() {
  const [expr, setExpr] = useState(DEFAULT_EXPR);
  const [xmin, setXmin] = useState("-10");
  const [xmax, setXmax] = useState("10");

  const [spec, setSpec] = useState<GraphSpecOut | null>(null);
  const [params, setParams] = useState<ParamOut[]>([]);
  const [graphLoading, setGraphLoading] = useState(false);
  const [graphError, setGraphError] = useState<unknown>(null);

  // 新增参数的表单
  const [paramName, setParamName] = useState("a");
  const [paramMin, setParamMin] = useState("-5");
  const [paramMax, setParamMax] = useState("5");
  const [paramStep, setParamStep] = useState("1");

  // 几何示意图
  const [geoKind, setGeoKind] = useState<GeoKind>("triangle");
  const [geoTriangle, setGeoTriangle] = useState([
    { x: "0", y: "0", label: "A" },
    { x: "4", y: "0", label: "B" },
    { x: "0", y: "3", label: "C" },
  ]);
  const [geoCircle, setGeoCircle] = useState({ x: "0", y: "0", r: "2" });
  const [geoAngle, setGeoAngle] = useState({ x: "0", y: "0", deg: "60", length: "4" });
  const [geoSpec, setGeoSpec] = useState<GeometrySpecOut | null>(null);
  const [geoLoading, setGeoLoading] = useState(false);
  const [geoError, setGeoError] = useState<unknown>(null);

  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const toNumber = (value: string, fallback: number) => {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : fallback;
  };

  const requestGraph = useCallback(
    async (nextExpr: string, nextParams: ParamOut[], nextXmin: number, nextXmax: number) => {
      setGraphLoading(true);
      setGraphError(null);
      try {
        const request = buildGraphRequest({
          expr: nextExpr,
          params: nextParams,
          xmin: nextXmin,
          xmax: nextXmax,
          samples: 401,
        });
        const data = await api.post<GraphSpecOut>("/api/v1/tools/function-graph", request);
        setSpec(data);
        setParams(data.params ?? []);
      } catch (err) {
        setSpec(null);
        setGraphError(err);
      } finally {
        setGraphLoading(false);
      }
    },
    [],
  );

  // 进页面先画一张默认图，避免空着让学生猜怎么用
  useEffect(() => {
    void requestGraph(DEFAULT_EXPR, [], -10, 10);
  }, [requestGraph]);

  useEffect(() => () => {
    if (timerRef.current) clearTimeout(timerRef.current);
  }, []);

  const draw = () => {
    void requestGraph(expr, params, toNumber(xmin, -10), toNumber(xmax, 10));
  };

  const addParam = () => {
    const name = paramName.trim();
    if (!name) return;
    const min = toNumber(paramMin, -5);
    const max = toNumber(paramMax, 5);
    if (max <= min) return;
    const next: ParamOut = {
      name,
      value: 0,
      min,
      max,
      step: toNumber(paramStep, 1),
      unit: "",
    };
    setParams((prev) => [...prev.filter((item) => item.name !== name), next]);
  };

  const removeParam = (name: string) => {
    setParams((prev) => prev.filter((item) => item.name !== name));
  };

  /** 拖动参数 → 重新请求 → 重绘（防抖，避免拖一次发一堆请求）。 */
  const onParamChange = (name: string, value: number) => {
    const next = withParamValue(params, name, value);
    setParams(next);
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = setTimeout(() => {
      void requestGraph(expr, next, toNumber(xmin, -10), toNumber(xmax, 10));
    }, 150);
  };

  const drawGeometry = async () => {
    setGeoLoading(true);
    setGeoError(null);
    try {
      let payload: Record<string, unknown>;
      if (geoKind === "triangle") {
        payload = {
          kind: "triangle",
          points: geoTriangle.map((point) => ({
            x: toNumber(point.x, 0),
            y: toNumber(point.y, 0),
            label: point.label,
          })),
        };
      } else if (geoKind === "circle") {
        payload = {
          kind: "circle",
          center: { x: toNumber(geoCircle.x, 0), y: toNumber(geoCircle.y, 0) },
          radius: toNumber(geoCircle.r, 1),
          label: "圆",
        };
      } else {
        payload = {
          kind: "angle",
          vertex: { x: toNumber(geoAngle.x, 0), y: toNumber(geoAngle.y, 0) },
          angle: toNumber(geoAngle.deg, 60),
          length: toNumber(geoAngle.length, 4),
        };
      }
      const data = await api.post<GeometrySpecOut>("/api/v1/tools/geometry-figure", payload);
      setGeoSpec(data);
    } catch (err) {
      setGeoSpec(null);
      setGeoError(err);
    } finally {
      setGeoLoading(false);
    }
  };

  return (
    <AppShell
      title="函数图与几何示意图"
      subtitle="拖动参数，图像立刻跟着变"
      icon={<Compass className="h-5 w-5" />}
    >
      <Card title="函数表达式" description="输入表达式，或点一个预设示例">
        <div className="space-y-4">
          <Field
            label="表达式"
            required
            hint="支持 x**2、sin(x)、1/x 这类写法；可以带参数，例如 a*x**2 + b*x + c"
          >
            <TextInput
              value={expr}
              onChange={(event) => setExpr(event.target.value)}
              placeholder={DEFAULT_EXPR}
            />
          </Field>

          <div>
            <p className="mb-2 text-sm text-muted">预设示例</p>
            <div className="flex flex-wrap gap-2">
              {PRESETS.map((preset) => (
                <Chip
                  key={preset.label}
                  active={expr === preset.expr}
                  onClick={() => setExpr(preset.expr)}
                >
                  {preset.label}
                </Chip>
              ))}
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="x 最小值">
              <TextInput
                type="number"
                value={xmin}
                onChange={(event) => setXmin(event.target.value)}
              />
            </Field>
            <Field label="x 最大值">
              <TextInput
                type="number"
                value={xmax}
                onChange={(event) => setXmax(event.target.value)}
              />
            </Field>
          </div>

          <Button onClick={draw} loading={graphLoading} icon={<LineChart className="h-4 w-4" />}>
            画图
          </Button>
        </div>
      </Card>

      <Card
        className="mt-5"
        title="可动参数"
        description="参数名要出现在表达式里（例如写 a*x**2 + b*x + c，就加 a、b、c）"
        extra={params.length ? <Badge tone="primary">{params.length} 个参数</Badge> : null}
      >
        <div className="grid gap-3 sm:grid-cols-4">
          <Field label="参数名">
            <TextInput value={paramName} onChange={(event) => setParamName(event.target.value)} />
          </Field>
          <Field label="最小值">
            <TextInput
              type="number"
              value={paramMin}
              onChange={(event) => setParamMin(event.target.value)}
            />
          </Field>
          <Field label="最大值">
            <TextInput
              type="number"
              value={paramMax}
              onChange={(event) => setParamMax(event.target.value)}
            />
          </Field>
          <Field label="步长">
            <TextInput
              type="number"
              value={paramStep}
              onChange={(event) => setParamStep(event.target.value)}
            />
          </Field>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Button variant="soft" onClick={addParam} icon={<Plus className="h-4 w-4" />}>
            添加参数
          </Button>
          {params.map((param) => (
            <Chip
              key={param.name}
              onClick={() => removeParam(param.name)}
              icon={<X className="h-3.5 w-3.5" />}
            >
              {param.name}
            </Chip>
          ))}
        </div>

        {params.length ? (
          <div className="mt-5">
            <ParamSliders params={params} onChange={(name, value) => onParamChange(name, value)} />
          </div>
        ) : (
          <p className="mt-4 text-base text-muted">
            还没有可动参数；在上面的表单里填一个参数名，点「添加参数」就能拖动它。
          </p>
        )}
      </Card>

      <Card
        className="mt-5"
        title="函数图像"
        description="曲线采样和关键点由服务端计算，前端只负责按坐标映射画出来"
        extra={
          graphLoading && spec ? (
            <Badge tone="info" size="sm">
              更新中
            </Badge>
          ) : null
        }
      >
        {graphLoading && !spec ? (
          <CardSkeleton lines={4} />
        ) : graphError ? (
          <ErrorState
            title="图画不出来"
            message={graphError instanceof Error ? graphError.message : "表达式可能写错了，检查一下再试。"}
            action={
              <Button size="sm" variant="soft" onClick={draw}>
                重试
              </Button>
            }
          />
        ) : spec ? (
          <>
            <FunctionGraphView spec={spec} />
            <div className="mt-4 grid gap-2 rounded-md border border-line bg-surface-2 px-4 py-3 sm:grid-cols-2">
              <p className="text-base text-muted">
                原式：<span className="font-medium text-fg">{spec.expr}</span>
              </p>
              <p className="text-base text-muted">
                代入后：
                <span className="font-medium text-fg">{spec.evaluated_expr ?? spec.expr}</span>
              </p>
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-4 text-sm text-muted">
              <span className="inline-flex items-center gap-1.5">
                <span className="inline-block h-1 w-5 rounded-pill bg-primary" />
                曲线
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="inline-block h-2.5 w-2.5 rounded-full bg-accent" />
                零点
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="inline-block h-2.5 w-2.5 rounded-full bg-warning" />
                关键点
              </span>
            </div>
          </>
        ) : (
          <EmptyState
            icon={<LineChart className="h-5 w-5" />}
            title="还没有图像"
            description="输入表达式后点「画图」，图像会显示在这里。"
          />
        )}
      </Card>

      <Card className="mt-5" title="几何示意图" description="填好顶点或半径，由服务端生成图形数据">
        <div className="space-y-4">
          <div>
            <p className="mb-2 text-sm text-muted">图形</p>
            <Segmented value={geoKind} onChange={setGeoKind} options={GEO_OPTIONS} />
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            {geoKind === "triangle"
              ? geoTriangle.map((point, index) => (
                  <div
                    key={point.label}
                    className="rounded-md border border-line bg-surface-2 p-3"
                  >
                    <div className="grid grid-cols-2 gap-2">
                      <Field label={`点 ${point.label} 的 x`}>
                        <TextInput
                          type="number"
                          value={point.x}
                          onChange={(event) =>
                            setGeoTriangle((prev) =>
                              prev.map((item, i) =>
                                i === index ? { ...item, x: event.target.value } : item,
                              ),
                            )
                          }
                        />
                      </Field>
                      <Field label={`点 ${point.label} 的 y`}>
                        <TextInput
                          type="number"
                          value={point.y}
                          onChange={(event) =>
                            setGeoTriangle((prev) =>
                              prev.map((item, i) =>
                                i === index ? { ...item, y: event.target.value } : item,
                              ),
                            )
                          }
                        />
                      </Field>
                    </div>
                  </div>
                ))
              : null}

            {geoKind === "circle" ? (
              <>
                <Field label="圆心 x">
                  <TextInput
                    type="number"
                    value={geoCircle.x}
                    onChange={(event) => setGeoCircle((prev) => ({ ...prev, x: event.target.value }))}
                  />
                </Field>
                <Field label="圆心 y">
                  <TextInput
                    type="number"
                    value={geoCircle.y}
                    onChange={(event) => setGeoCircle((prev) => ({ ...prev, y: event.target.value }))}
                  />
                </Field>
                <Field label="半径">
                  <TextInput
                    type="number"
                    value={geoCircle.r}
                    onChange={(event) => setGeoCircle((prev) => ({ ...prev, r: event.target.value }))}
                  />
                </Field>
              </>
            ) : null}

            {geoKind === "angle" ? (
              <>
                <Field label="顶点 x">
                  <TextInput
                    type="number"
                    value={geoAngle.x}
                    onChange={(event) => setGeoAngle((prev) => ({ ...prev, x: event.target.value }))}
                  />
                </Field>
                <Field label="顶点 y">
                  <TextInput
                    type="number"
                    value={geoAngle.y}
                    onChange={(event) => setGeoAngle((prev) => ({ ...prev, y: event.target.value }))}
                  />
                </Field>
                <Field label="角度（度）">
                  <TextInput
                    type="number"
                    value={geoAngle.deg}
                    onChange={(event) => setGeoAngle((prev) => ({ ...prev, deg: event.target.value }))}
                  />
                </Field>
                <Field label="边长">
                  <TextInput
                    type="number"
                    value={geoAngle.length}
                    onChange={(event) => setGeoAngle((prev) => ({ ...prev, length: event.target.value }))}
                  />
                </Field>
              </>
            ) : null}
          </div>

          <div>
            <Button
              onClick={() => void drawGeometry()}
              loading={geoLoading}
              icon={<Shapes className="h-4 w-4" />}
            >
              画示意图
            </Button>
          </div>

          <div>
            {geoLoading && !geoSpec ? (
              <CardSkeleton lines={3} />
            ) : geoError ? (
              <ErrorState
                title="示意图没画出来"
                message={geoError instanceof Error ? geoError.message : "参数可能不合法，检查一下再试。"}
                action={
                  <Button size="sm" variant="soft" onClick={() => void drawGeometry()}>
                    重试
                  </Button>
                }
              />
            ) : geoSpec ? (
              <GeometryFigureView spec={geoSpec} />
            ) : (
              <EmptyState
                icon={<Shapes className="h-5 w-5" />}
                title="还没有画示意图"
                description="填好顶点、圆心或角度后点「画示意图」就能看到图形。"
              />
            )}
          </div>
        </div>
      </Card>
    </AppShell>
  );
}
