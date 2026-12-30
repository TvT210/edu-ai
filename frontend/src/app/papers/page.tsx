"use client";

import { useEffect, useState } from "react";

import { BlueprintEditor } from "@/components/domain/papers/BlueprintEditor";
import { PaperPreview } from "@/components/domain/papers/PaperPreview";
import { QuestionBank } from "@/components/domain/papers/QuestionBank";
import { Badge, Button, Card } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import type { Blueprint, ExportOut, PaperOut } from "@/lib/types";

const INITIAL_BLUEPRINT: Blueprint = {
  items: [
    { question_type: "single_choice", count: 2, score: 3 },
    { question_type: "fill_blank", count: 1, score: 4 },
    { question_type: "subjective", count: 1, score: 8 },
  ],
  difficulty_ratio: { 基础: 60, 提高: 30, 挑战: 10 },
  knowledge_points: [],
};

/**
 * 智能组卷页（归属 A）。
 * 规则：只有已审题能进卷；配比不足服务端会报错，页面如实展示缺口，不自己凑数。
 */
export default function PapersPage() {
  const [title, setTitle] = useState("期中测试卷（数学）");
  const [subject, setSubject] = useState("数学");
  const [blueprint, setBlueprint] = useState<Blueprint>(INITIAL_BLUEPRINT);
  const [paper, setPaper] = useState<PaperOut | null>(null);
  const [exportInfo, setExportInfo] = useState<ExportOut | null>(null);
  const [composing, setComposing] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState("");

  const totalCount = blueprint.items.reduce((sum, item) => sum + item.count, 0);

  const compose = async () => {
    setComposing(true);
    setError("");
    setExportInfo(null);
    try {
      const data = await api.post<PaperOut>("/api/v1/papers/compose", {
        title,
        subject,
        blueprint,
      });
      setPaper(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "组卷失败，请稍后再试");
      setPaper(null);
    } finally {
      setComposing(false);
    }
  };

  const doExport = async (format: "docx" | "md", includeAnswers: boolean) => {
    if (!paper) return;
    setExporting(true);
    setError("");
    try {
      const data = await api.post<ExportOut>(`/api/v1/papers/${paper.id}/export`, {
        format,
        include_answers: includeAnswers,
      });
      setExportInfo(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "导出失败，请稍后再试");
    } finally {
      setExporting(false);
    }
  };

  // ?preview=1：打开就按当前配比试组一次（自检/演示用，正常进入不触发）
  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("preview") === "1") {
      void compose();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <main className="mx-auto max-w-4xl px-5 pt-6 pb-28">
      <header className="enter flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">智能组卷 🧾</h1>
          <p className="mt-1 text-base text-slate-500">
            配好题型与难度比例，自动从已审题里抽题，直接导出 Word
          </p>
        </div>
        <span className="flex h-12 w-12 items-center justify-center rounded-full bg-tone-purple/15 text-2xl">
          📝
        </span>
      </header>

      <Card
        className="mt-5"
        delay={60}
        title="试卷信息"
        extra={<Badge tone="brand">预计 {totalCount} 题</Badge>}
      >
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="flex flex-col gap-1 text-sm text-slate-500">
            试卷名称
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="rounded-card border border-surface-line bg-white px-4 py-3 text-base text-ink"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm text-slate-500">
            学科
            <input
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              className="rounded-card border border-surface-line bg-white px-4 py-3 text-base text-ink"
            />
          </label>
        </div>
      </Card>

      <Card className="mt-5" delay={120} title="配比设置">
        <BlueprintEditor value={blueprint} onChange={setBlueprint} />
        <div className="mt-5 flex flex-wrap items-center gap-3">
          <Button onClick={compose} loading={composing}>
            生成试卷草稿
          </Button>
          <span className="text-sm text-slate-500">只从「已审题」里抽题，配比不足会直接提示缺口</span>
        </div>
      </Card>

      {error ? (
        <div className="enter mt-5 rounded-card border border-rose-200 bg-rose-50 px-5 py-4">
          <p className="text-base font-semibold text-rose-700">组卷没成功</p>
          <p className="mt-1 text-base text-rose-600">{error}</p>
        </div>
      ) : null}

      {paper ? (
        <Card
          className="mt-5"
          delay={60}
          title={`试卷预览 · ${paper.title}`}
          extra={<Badge tone="ok">{paper.total_score} 分</Badge>}
        >
          <PaperPreview
            paper={paper}
            exporting={exporting}
            exportInfo={exportInfo}
            onExport={doExport}
          />
        </Card>
      ) : null}

      <Card
        className="mt-5"
        delay={180}
        title="题库"
        extra={<Badge tone="warn">只有「已审」题能进卷</Badge>}
      >
        <QuestionBank />
      </Card>
    </main>
  );
}
