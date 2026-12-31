import type { ReactNode } from "react";

/**
 * 数据表格：列定义 + 行数据；空数据与加载态各自有说法。
 * 共享层只增不改（既有导出不动）。
 */

export type Column<T> = {
  key: string;
  title: string;
  align?: "left" | "right";
  width?: string;
  render?: (row: T, index: number) => ReactNode;
};

export function DataTable<T>({
  columns,
  rows,
  empty = "暂无数据",
  caption,
}: {
  columns: Column<T>[];
  rows: T[];
  empty?: string;
  caption?: string;
}) {
  if (!rows.length) {
    return (
      <div className="rounded-card border border-dashed border-surface-line bg-white/60 px-5 py-8 text-center text-sm text-slate-500">
        {empty}
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-base">
        {caption ? <caption className="mb-2 text-left text-sm text-slate-500">{caption}</caption> : null}
        <thead>
          <tr className="border-b border-surface-line text-sm text-slate-500">
            {columns.map((col) => (
              <th
                key={col.key}
                scope="col"
                style={col.width ? { width: col.width } : undefined}
                className={`px-3 py-2 font-medium ${col.align === "right" ? "text-right" : "text-left"}`}
              >
                {col.title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index} className="border-b border-surface-line/70 last:border-0">
              {columns.map((col) => (
                <td
                  key={col.key}
                  className={`px-3 py-3 align-middle ${col.align === "right" ? "text-right tabular-nums" : "text-left"}`}
                >
                  {col.render ? col.render(row, index) : String((row as Record<string, unknown>)[col.key] ?? "")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
