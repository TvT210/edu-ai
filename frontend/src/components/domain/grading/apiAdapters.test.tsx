import { beforeEach, describe, expect, it, vi } from "vitest";

/**
 * 资料域与批改域的数据适配层（mock 模式）。
 *
 * 为什么要有这个用例：真实后端把资料详情和文本块分开返回，
 * mock 层一律返回列表——适配层要在两种形状下都拿到正确的数据，
 * 否则页面切换模式就会空掉。
 */
describe("mock 模式适配", () => {
  beforeEach(() => {
    vi.resetModules();
    vi.stubEnv("NEXT_PUBLIC_USE_MOCK", "1");
  });

  it("资料列表 / 详情 / 检索 / 整理", async () => {
    const materials = await import("@/components/domain/materials/materialsApi");

    const list = await materials.fetchMaterials();
    expect(list.length).toBeGreaterThan(0);
    expect(list[0].id).toBe("m-0001");

    const { detail, blocks } = await materials.fetchMaterialDetail("m-0001");
    expect(detail?.id).toBe("m-0001");
    expect(detail?.title).toBe("二次函数笔记（必修）");
    expect(blocks.length).toBeGreaterThan(0);
    expect(blocks[0].text).toContain("对称轴");

    const hits = await materials.searchMaterials("对称轴");
    expect(hits.length).toBeGreaterThan(0);
    expect(hits[0].char_start).toBe(96);

    const analysis = await materials.analyzeMaterial("m-0001");
    expect(analysis.result.summary.length).toBeGreaterThan(0);
    expect(analysis.result.knowledge_points.length).toBeGreaterThan(0);
    expect(analysis.result.knowledge_points[0].name).toBe("二次函数的图像与性质");
  });

  it("作业 / 提交 / 判分结果 / 依据", async () => {
    const grading = await import("@/components/domain/grading/gradingApi");

    const assignment = await grading.fetchAssignment("assign-mock-001");
    expect(assignment?.items.length).toBe(3);
    expect(assignment?.items[0]?.options?.length).toBe(3);

    const submission = await grading.submitAnswers(
      "assign-mock-001",
      { "1": "A", "2": "8", "3": "顶点 (2, -1)" },
      "key-1",
    );
    expect(submission.grading_task_id).toBeTruthy();

    const result = await grading.fetchResult(submission.grading_task_id);
    expect(result?.total_score).toBe(11);
    expect(result?.objective[0].rule_id).toBe("R-CHOICE-01");
    expect(result?.subjective[0].pending_review).toBe(true);

    const details = await grading.fetchDetails(submission.grading_task_id);
    expect(details.details.length).toBeGreaterThan(0);
    expect(details.details[0].source).toBe("rule");
  });

  it("错题本 / 重做", async () => {
    const grading = await import("@/components/domain/grading/gradingApi");

    const items = await grading.fetchErrorBook({});
    expect(items.length).toBeGreaterThan(0);
    expect(items[0].status).toBe("待订正");

    const redo = await grading.redoError(items[0].id, "答案");
    expect(redo.redo.correct).toBe(true);
    expect(redo.error.status).toBe("已订正");
  });
});
