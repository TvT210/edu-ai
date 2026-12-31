import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { DataTable } from "@/components/ui/Table";

describe("DataTable", () => {
  it("按列定义渲染行数据", () => {
    render(
      <DataTable
        columns={[
          { key: "name", title: "题目" },
          { key: "score", title: "得分", align: "right" },
        ]}
        rows={[
          { name: "二次函数对称轴", score: 3 },
          { name: "乘方运算", score: 0 },
        ]}
      />,
    );

    expect(screen.getByText("二次函数对称轴")).toBeInTheDocument();
    expect(screen.getByText("得分")).toBeInTheDocument();
    expect(screen.getAllByRole("row")).toHaveLength(3); // 表头 + 两行
  });

  it("没有数据时给出空态文案", () => {
    render(<DataTable columns={[{ key: "name", title: "题目" }]} rows={[]} empty="还没有错题" />);
    expect(screen.getByText("还没有错题")).toBeInTheDocument();
  });
});
