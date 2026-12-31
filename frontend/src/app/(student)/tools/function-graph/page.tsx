"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { FunctionGraphView } from "@/components/domain/tools/FunctionGraphView";
import { GeometryFigureView } from "@/components/domain/tools/GeometryFigureView";
import { ParamSliders } from "@/components/domain/tools/ParamSliders";
import {
  buildGraphRequest,
  withParamValue,
} from "@/components/domain/tools/graphMath";
import { PageShell } from "@/components/domain/shell/PageShell";
import {
  Badge,
  Button,
  Card,
  CardSkeleton,
  ErrorState,
  Field,
  Select,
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
    <PageShell
      title="函数图与几何示意图"
      subtitle="拖动参数，图像立刻跟着变"
      icon="📐"
    >
      <Card title="函数表达式">
        <div className="space-y-3">
          <Field label="表达式" required hint="支持 x**2、sin(x)、1/x 这类写法；可以带参数，例如 a*x**2 + b*x + c">
            <TextInput
              value={expr}
              onChange={(event) => setExpr(event.target.value)}
              placeholder={DEFAULT_EXPR}
            />
          </Field>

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

          <div className="flex flex-wrap items-center gap-2">
            {PRESETS.map((preset) => (
              <button
                key={preset.label}
                type="button"
                onClick={() => setExpr(preset.expr)}
                className="rounded-pill border border-surface-line bg-white px-3 py-1.5 text-sm text-slate-600 hover:bg-brand-soft hover:text-brand"
              >
                {preset.label}
              </button>
            ))}
          </div>

          <Button onClick={draw} loading={graphLoading}>
            画图
          </Button>
        </div>
      </Card>

      <Card
        className="mt-5"
        title="可动参数"
        extra={params.length ? <Badge tone="brand">{params.length} 个参数</Badge> : null}
      >
        <p className="text-sm text-slate-500">
          参数名要出现在表达式里（例如表达式写 a*x**2 + b*x + c，就加 a、b、c）。
        </p>

        <div className="mt-3 grid gap-3 sm:grid-cols-4">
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

        <div className="mt-3 flex flex-wrap items-center gap-3">
          <Button variant="soft" onClick={addParam}>
            添加参数
          </Button>
          {params.map((param) => (
            <button
              key={param.name}
              type="button"
              onClick={() => removeParam(param.name)}
              className="rounded-pill border border-surface-line bg-white px-3 py-1 text-sm text-slate-500 hover:bg-rose-50 hover:text-rose-600"
            >
              {param.name} ×
            </button>
          ))}
        </div>

        {params.length ? (
          <div className="mt-5">
            <ParamSliders params={params} onChange={(name, value) => onParamChange(name, value)} />
          </div>
        ) : null}
      </Card>

      <Card className="mt-5" title="图像">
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
            <div className="mt-3 flex flex-wrap items-center gap-2 text-sm text-slate-500">
              <span>
                原式：<span className="font-medium text-ink">{spec.expr}</span>
              </span>
              {spec.evaluated_expr && spec.evaluated_expr !== spec.expr ? (
                <span>
                  代入后：<span className="font-medium text-ink">{spec.evaluated_expr}</span>
                </span>
              ) : null}
            </div>
            <div className="mt-2 flex flex-wrap gap-3 text-xs text-slate-400">
              <span className="inline-flex items-center gap-1">
                <span className="inline-block h-1 w-4 rounded-pill bg-brand" />曲线
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="inline-block h-2 w-2 rounded-full bg-tone-pink" />零点
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="inline-block h-2 w-2 rounded-full bg-tone-yellow" />关键点
              </span>
            </div>
          </>
        ) : (
          <CardSkeleton lines={3} />
        )}
      </Card>

      <Card className="mt-5" title="几何示意图">
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label="图形">
            <Select value={geoKind} onChange={(event) => setGeoKind(event.target.value as GeoKind)}>
              <option value="triangle">三角形</option>
              <option value="circle">圆</option>
              <option value="angle">角</option>
            </Select>
          </Field>

          {geoKind === "triangle"
            ? geoTriangle.map((point, index) => (
                <div key={point.label} className="grid grid-cols-2 gap-2">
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

        <div className="mt-4">
          <Button onClick={() => void drawGeometry()} loading={geoLoading}>
            画示意图
          </Button>
        </div>

        <div className="mt-4">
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
          ) : null}
        </div>
      </Card>
    </PageShell>
  );
}
