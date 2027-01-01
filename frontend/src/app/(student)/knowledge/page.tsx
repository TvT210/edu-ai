"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";

import {
  BookOpenCheck,
  BrainCircuit,
  Lightbulb,
  ListChecks,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";

import { DiagnosisPanel } from "@/components/domain/knowledge/DiagnosisPanel";
import {
  errorMessage,
  isSampleInsufficient,
  sampleInsufficientText,
  summarize,
} from "@/components/domain/knowledge/knowledgeMeta";
import { KnowledgeMatrixHeatmap } from "@/components/domain/knowledge/KnowledgeMatrixHeatmap";
import { PlanList } from "@/components/domain/knowledge/PlanCard";
import type {
  DiagnosesOut,
  MatrixOut,
  PlanKind,
  PlanOut,
} from "@/components/domain/knowledge/types";
import { AppShell } from "@/components/domain/shell/AppShell";
import {
  Badge,
  Button,
  Card,
  CardSkeleton,
  EmptyState,
  ErrorState,
  Field,
  Select,
  Skeleton,
  StatCard,
  Tabs,
} from "@/components/ui";
import { api } from "@/lib/api";
import { useSession } from "@/lib/session";

const SUBJECTS = ["数学", "英语", "物理", "化学"];

const PLAN_TABS: { key: PlanKind; label: string; icon: ReactNode }[] = [
  { key: "preview", label: "预习", icon: <BookOpenCheck className="h-4 w-4" /> },
  { key: "review", label: "复习", icon: <ListChecks className="h-4 w-4" /> },
  { key: "habit", label: "习惯调整", icon: <Lightbulb className="h-4 w-4" /> },
];

/**
 * 我的知识矩阵（学生）。
 *
 * 把「做题情况 + 学习进度 + 考点/知识点」合成一张矩阵，
 * 再由矩阵推出**预习 / 复习 / 习惯调整**三类计划。
 *
 * 隐私红线：只面向本人，不做排名，不显示同学的分数。
 */
export default function StudentKnowledgePage() {
  const { session } = useSession();
  const [subject, setSubject] = useState(SUBJECTS[0]);
  const [planKind, setPlanKind] = useState<PlanKind>("review");

  const [matrix, setMatrix] = useState<MatrixOut | null>(null);
  const [diagnoses, setDiagnoses] = useState<DiagnosesOut | null>(null);
  const [plans, setPlans] = useState<Record<PlanKind, PlanOut[]>>({
    preview: [],
    review: [],
    habit: [],
  });

  const [loadingMatrix, setLoadingMatrix] = useState(true);
  const [loadingDiagnoses, setLoadingDiagnoses] = useState(true);
  const [loadingPlans, setLoadingPlans] = useState(true);
  const [matrixError, setMatrixError] = useState<unknown>(null);
  const [diagnosesError, setDiagnosesError] = useState<unknown>(null);
  const [plansError, setPlansError] = useState<unknown>(null);
  const requestSeq = useRef(0);

  const load = useCallback(async (nextSubject: string, studentId: string) => {
    // 切换学科时旧请求可能后到，用序号把过期结果丢掉，避免新旧数据混在一起
    const requestId = ++requestSeq.current;
    const query = `subject=${encodeURIComponent(nextSubject)}&student_id=${encodeURIComponent(studentId)}`;

    setLoadingMatrix(true);
    setMatrixError(null);
    try {
      const data = await api.get<MatrixOut>(`/api/v1/knowledge/matrix?${query}`);
      if (requestId !== requestSeq.current) return;
      setMatrix(data);
    } catch (err) {
      if (requestId !== requestSeq.current) return;
      setMatrix(null);
      setMatrixError(err);
    } finally {
      if (requestId === requestSeq.current) setLoadingMatrix(false);
    }

    setLoadingDiagnoses(true);
    setDiagnosesError(null);
    try {
      const data = await api.get<DiagnosesOut>(`/api/v1/knowledge/diagnoses?${query}`);
      if (requestId !== requestSeq.current) return;
      setDiagnoses(data);
    } catch (err) {
      if (requestId !== requestSeq.current) return;
      setDiagnoses(null);
      setDiagnosesError(err);
    } finally {
      if (requestId === requestSeq.current) setLoadingDiagnoses(false);
    }

    setLoadingPlans(true);
    setPlansError(null);
    try {
      const data = await api.get<PlanOut[] | PlanOut>(
        `/api/v1/knowledge/plans?student_id=${encodeURIComponent(studentId)}`,
      );
      if (requestId !== requestSeq.current) return;
      // 列表接口返回数组；演示数据可能只给一份计划，两种都接住
      const rows = Array.isArray(data) ? data : [data];
      const grouped: Record<PlanKind, PlanOut[]> = { preview: [], review: [], habit: [] };
      for (const plan of rows) {
        grouped[plan.kind] = [...(grouped[plan.kind] ?? []), plan];
      }
      setPlans(grouped);
    } catch (err) {
      if (requestId !== requestSeq.current) return;
      setPlansError(err);
    } finally {
      if (requestId === requestSeq.current) setLoadingPlans(false);
    }
  }, []);

  useEffect(() => {
    void load(subject, session.userId);
  }, [load, subject, session.userId]);

  /** 生成一类计划（写入 study_plans，随后读回展示）。 */
  const generatePlan = useCallback(
    async (kind: PlanKind) => {
      setPlansError(null);
      try {
        const created = await api.post<PlanOut>("/api/v1/knowledge/plans", {
          student_id: session.userId,
          subject,
          kind,
        });
        setPlans((prev) => ({ ...prev, [kind]: [created, ...(prev[kind] ?? [])] }));
      } catch (err) {
        setPlansError(err);
      }
    },
    [session.userId, subject],
  );

  const sampleInsufficient = isSampleInsufficient(matrixError);
  const summary = matrix?.summary ?? summarize([]);
  // 覆盖率百分比：后端给了就用，没给（演示数据）就按比例自己算
  const coveragePercent =
    summary.coverage_percent ?? Math.round((summary.coverage ?? 0) * 100);
  const planItems = plans[planKind].flatMap((plan) => plan.items);

  return (
    <AppShell
      title="我的知识矩阵"
      subtitle="做题情况 · 学习进度 · 考点标签合成的一张图"
      icon={<BrainCircuit className="h-5 w-5" />}
      actions={
        <div className="flex flex-wrap items-end gap-3">
          <Field label="学科">
            <Select
              className="w-32"
              value={subject}
              onChange={(event) => setSubject(event.target.value)}
            >
              {SUBJECTS.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </Select>
          </Field>
          <Button
            variant="secondary"
            onClick={() => void load(subject, session.userId)}
            loading={loadingMatrix}
            icon={<RefreshCw className="h-4 w-4" />}
          >
            刷新
          </Button>
        </div>
      }
    >
      <Card variant="highlight" className="mb-5">
        <div className="flex items-start gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-primary-soft text-primary">
            <ShieldCheck aria-hidden className="h-5 w-5" />
          </span>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-base font-semibold text-fg">这张矩阵只给你自己看</p>
              <Badge tone="primary" size="sm">
                仅本人可见
              </Badge>
            </div>
            <p className="mt-1 text-base text-muted">
              掌握度来自你的真实作答，进度来自题库覆盖；
              <span className="font-medium text-fg">样本不够就不给数字，也不硬下结论</span>。
            </p>
          </div>
        </div>
      </Card>

      <Card
        title={`知识矩阵 · ${subject}`}
        description="按维度分组，格子颜色代表掌握情况"
        extra={
          matrix ? (
            <Badge tone="primary">
              已覆盖 {summary.covered_points} / {summary.total_points} 个知识点
            </Badge>
          ) : null
        }
      >
        {loadingMatrix ? (
          <div className="space-y-3">
            <Skeleton className="h-5 w-1/3" />
            <Skeleton className="h-24 w-full" />
            <Skeleton className="h-24 w-full" />
          </div>
        ) : sampleInsufficient ? (
          <div className="rounded-md border border-warning/25 bg-warning-soft px-5 py-4">
            <p className="text-base font-semibold text-fg">样本不足，暂不算掌握度</p>
            <p className="mt-1 text-base text-fg">{sampleInsufficientText(subject)}</p>
            <div className="mt-3">
              <Button size="sm" variant="soft" onClick={() => void load(subject, session.userId)}>
                重新检查
              </Button>
            </div>
          </div>
        ) : matrixError ? (
          <ErrorState
            title="知识矩阵没取到"
            message={errorMessage(matrixError, "网络好像有点问题，稍后再试试。")}
            action={
              <Button size="sm" variant="soft" onClick={() => void load(subject, session.userId)}>
                重试
              </Button>
            }
          />
        ) : matrix && matrix.cells.length ? (
          <>
            <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
              <StatCard
                label="知识点覆盖率"
                value={coveragePercent}
                unit="%"
                tone="info"
              />
              <StatCard label="薄弱知识点" value={summary.weak_points} unit="个" tone="warning" />
              <StatCard label="优势知识点" value={summary.strong_points} unit="个" tone="success" />
              <StatCard
                label="平均掌握度"
                value={summary.average_mastery ?? 0}
                unit="%"
                tone="primary"
              />
            </div>
            <KnowledgeMatrixHeatmap cells={matrix.cells} />
          </>
        ) : (
          <EmptyState
            icon={<BrainCircuit className="h-5 w-5" />}
            title="这个学科还没有学习记录"
            description="做完几道题、提交一次作业，这里就会长出你的知识矩阵。"
          />
        )}
      </Card>

      <Card
        className="mt-5"
        title="为什么做不动"
        description="沿前置关系回溯找真正的短板，样本不足时只提示补样本"
      >
        {loadingDiagnoses ? (
          <CardSkeleton lines={3} />
        ) : diagnosesError ? (
          <ErrorState
            title="归因没取到"
            message={errorMessage(diagnosesError, "网络好像有点问题，稍后再试试。")}
            action={
              <Button size="sm" variant="soft" onClick={() => void load(subject, session.userId)}>
                重试
              </Button>
            }
          />
        ) : diagnoses ? (
          <DiagnosisPanel items={diagnoses.items} />
        ) : (
          <EmptyState
            icon={<BrainCircuit className="h-5 w-5" />}
            title="暂时没有归因结果"
            description="多做几道题，卡点就会显出来。"
          />
        )}
      </Card>

      <Card
        className="mt-5"
        title="学习计划"
        description="预习 / 复习 / 习惯调整，每条都给出可执行动作"
        extra={
          <Button
            size="sm"
            variant="soft"
            onClick={() => void generatePlan(planKind)}
            icon={<RefreshCw className="h-4 w-4" />}
          >
            生成本类计划
          </Button>
        }
      >
        <Tabs
          items={PLAN_TABS.map((tab) => ({
            ...tab,
            badge:
              plans[tab.key].length ? (
                <Badge tone="neutral" size="sm">
                  {plans[tab.key].length}
                </Badge>
              ) : null,
          }))}
          value={planKind}
          onChange={(key) => setPlanKind(key as PlanKind)}
        />

        <div className="mt-4">
          {loadingPlans ? (
            <CardSkeleton lines={3} />
          ) : plansError ? (
            <ErrorState
              title="计划没取到"
              message={errorMessage(plansError, "网络好像有点问题，稍后再试试。")}
              action={
                <Button size="sm" variant="soft" onClick={() => void load(subject, session.userId)}>
                  重试
                </Button>
              }
            />
          ) : (
            <PlanList kind={planKind} items={planItems} />
          )}
        </div>
      </Card>
    </AppShell>
  );
}
