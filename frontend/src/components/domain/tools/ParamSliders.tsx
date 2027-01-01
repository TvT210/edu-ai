"use client";

import { Slider } from "@/components/ui";
import type { ParamOut } from "@/lib/types";

/**
 * 可动参数滑块组。
 *
 * 每个参数一个滑块，拖动后由上层重新请求服务端取图（前端不自己算曲线）。
 */
export function ParamSliders({
  params,
  onChange,
}: {
  params: ParamOut[];
  onChange: (name: string, value: number) => void;
}) {
  if (!params.length) return null;

  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {params.map((param) => (
        <div
          key={param.name}
          className="rounded-md border border-line bg-surface-2 px-4 py-3"
        >
          <Slider
            label={`参数 ${param.name}`}
            value={param.value}
            min={param.min}
            max={param.max}
            step={param.step}
            unit={param.unit}
            onChange={(value) => onChange(param.name, value)}
          />
        </div>
      ))}
    </div>
  );
}
