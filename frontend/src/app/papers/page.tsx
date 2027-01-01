"use client";

import { useEffect, useState } from "react";

import { FileSpreadsheet, RotateCcw, Sparkles } from "lucide-react";

import { BlueprintEditor } from "@/components/domain/papers/BlueprintEditor";
import { PaperPreview } from "@/components/domain/papers/PaperPreview";
import { QuestionBank } from "@/components/domain/papers/QuestionBank";
import { AppShell } from "@/components/domain/shell/AppShell";
import { Badge, Button, Card, ErrorState, Field, TextInput } from "@/components/ui";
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
  const [errorFrom, setErrorFrom] = useState<"compose" | "export" | null>(null);
  const [lastExport, setLastExport] = useState<{
    format: "docx" | "md";
    includeAnswers: boolean;
  } | null>(null);

  const totalCount = blueprint.items.reduce((sum, item) => sum + item.count, 0);

  const compose = async () => {
    setComposing(true);
    setError("");
    setErrorFrom(null);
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
      setErrorFrom("compose");
      setPaper(null);
    } finally {
      setComposing(false);
    }
  };

  const doExport = async (format: "docx" | "md", includeAnswers: boolean) => {
    if (!paper) return;
    setExporting(true);
    setError("");
    setErrorFrom(null);
    setLastExport({ format, includeAnswers });
    try {
      const data = await api.post<ExportOut>(`/api/v1/papers/${paper.id}/export`, {
        format,
        include_answers: includeAnswers,
      });
      setExportInfo(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "导出失败，请稍后再试");
      setErrorFrom("export");
    } finally {
      setExporting(false);
    }
  };

  // 失败后按来源重试：导出失败重发导出，组卷失败重新组卷
  const retry = () => {
    if (errorFrom === "export" && lastExport) {
      void doExport(lastExport.format, lastExport.includeAnswers);
      return;
    }
    void compose();
  };

  // ?preview=1：打开就按当前配比试组一次（自检/演示用，正常进入不触发）
  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("preview") === "1") {
      void compose();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <AppShell
      title="智能组卷"
      subtitle="配好题型与难度比例，自动从已审题里抽题，直接导出 Word"
      icon={<FileSpreadsheet className="h-5 w-5" />}
      actions={<Badge tone="warning">只有「已审」题能进卷</Badge>}
    >
      <div className="grid gap-5">
        <Card
          delay={60}
          title="试卷信息"
          description="名称和学科会写进导出的卷头"
          extra={<Badge tone="primary">预计 {totalCount} 题</Badge>}
        >
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="试卷名称" required>
              <TextInput
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="例如：期中测试卷（数学）"
              />
            </Field>
            <Field label="学科">
              <TextInput
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="例如：数学"
              />
            </Field>
          </div>
        </Card>

        <Card
          delay={120}
          title="配比设置"
          description="题型题数、每题分值与难度比例都在这里调"
        >
          <BlueprintEditor value={blueprint} onChange={setBlueprint} />
          <div className="mt-5 flex flex-wrap items-center gap-3 border-t border-line pt-4">
            <Button
              onClick={compose}
              loading={composing}
              icon={<Sparkles aria-hidden className="h-4 w-4" />}
            >
              生成试卷草稿
            </Button>
            <span className="text-sm text-muted">
              只从「已审题」里抽题，配比不足会直接提示缺口
            </span>
          </div>
        </Card>

        {error ? (
          <ErrorState
            title={errorFrom === "export" ? "导出没成功" : "组卷没成功"}
            message={error}
            action={
              <Button
                size="sm"
                variant="soft"
                icon={<RotateCcw aria-hidden className="h-4 w-4" />}
                onClick={retry}
              >
                重试
              </Button>
            }
          />
        ) : null}

        {paper ? (
          <Card
            delay={60}
            title={`试卷预览 · ${paper.title}`}
            description="题号、题型、分值与导出都在这里"
            extra={<Badge tone="success">{paper.total_score} 分</Badge>}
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
          delay={180}
          title="题库"
          description="筛选题型、审题状态和难度；已审题才可被抽中"
          extra={<Badge tone="warning">已审才可进卷</Badge>}
        >
          <QuestionBank />
        </Card>
      </div>
    </AppShell>
  );
}
