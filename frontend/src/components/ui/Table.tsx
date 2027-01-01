import type { ReactNode } from "react";

/**
 * 数据表格：列定义 + 行数据；空数据与加载态各自有说法。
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
  dense = false,
}: {
  columns: Column<T>[];
  rows: T[];
  empty?: string;
  caption?: string;
  dense?: boolean;
}) {
  if (!rows.length) {
    return (
      <div className="rounded-md border border-dashed border-line bg-surface-2 px-5 py-8 text-center text-sm text-muted">
        {empty}
      </div>
    );
  }

  const cellPad = dense ? "px-3 py-2" : "px-3.5 py-3";

  return (
    <div className="overflow-x-auto rounded-md border border-line">
      <table className="w-full border-collapse text-base">
        {caption ? (
          <caption className="px-3.5 py-2 text-left text-sm text-muted">{caption}</caption>
        ) : null}
        <thead>
          <tr className="border-b border-line bg-surface-2 text-sm text-muted">
            {columns.map((col) => (
              <th
                key={col.key}
                scope="col"
                style={col.width ? { width: col.width } : undefined}
                className={`${cellPad} font-medium ${col.align === "right" ? "text-right" : "text-left"}`}
              >
                {col.title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line/70">
          {rows.map((row, index) => (
            <tr key={index} className="transition-colors hover:bg-surface-2/70">
              {columns.map((col) => (
                <td
                  key={col.key}
                  className={`${cellPad} align-middle ${
                    col.align === "right" ? "text-right tabular-nums" : "text-left"
                  }`}
                >
                  {col.render
                    ? col.render(row, index)
                    : String((row as Record<string, unknown>)[col.key] ?? "")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
