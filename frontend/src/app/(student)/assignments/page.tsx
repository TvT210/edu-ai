"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { ClipboardCheck, ClipboardList, Info } from "lucide-react";

import { AssignmentForm } from "@/components/domain/grading/AssignmentForm";
import { GradingDetailsPanel } from "@/components/domain/grading/GradingDetailsPanel";
import { GradingResultPanel } from "@/components/domain/grading/GradingResultPanel";
import { newIdempotencyKey } from "@/components/domain/grading/gradingMeta";
import {
  fetchAssignment,
  fetchAssignments,
  fetchDetails,
  fetchResult,
  fetchTask,
  submitAnswers,
} from "@/components/domain/grading/gradingApi";
import { AppShell } from "@/components/domain/shell/AppShell";
import {
  Badge,
  Button,
  Card,
  CardSkeleton,
  EmptyState,
  ErrorState,
  Field,
  Progress,
  Select,
  TextInput,
} from "@/components/ui";
import { ApiError } from "@/lib/api";
import type {
  AssignmentOut,
  AssignmentSummaryOut,
  GradingDetailsOut,
  GradingResultOut,
  GradingTaskOut,
} from "@/lib/types";

/** 后端未提供列表或列表为空时的默认演示 ID（mock 模式预填）。 */
const DEFAULT_ASSIGNMENT_ID = "assign-mock-001";

export default function AssignmentsPage() {
  const [assignmentId, setAssignmentId] = useState(DEFAULT_ASSIGNMENT_ID);
  const [assignmentList, setAssignmentList] = useState<AssignmentSummaryOut[]>([]);
  const [assignment, setAssignment] = useState<AssignmentOut | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState("");

  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [submitErrorTone, setSubmitErrorTone] = useState<"danger" | "warning">("danger");

  const [task, setTask] = useState<GradingTaskOut | null>(null);
  const [result, setResult] = useState<GradingResultOut | null>(null);
  const [details, setDetails] = useState<GradingDetailsOut | null>(null);
  const [resultError, setResultError] = useState("");

  // 同一次作答用一个幂等键：重复点提交不会重复判分
  const idempotencyKey = useRef(newIdempotencyKey());

  const loadAssignment = useCallback(async (id: string) => {
    const keyword = id.trim();
    if (!keyword) return;
    setLoading(true);
    setLoadError("");
    setAssignment(null);
    setAnswers({});
    setTask(null);
    setResult(null);
    setDetails(null);
    setResultError("");
    setSubmitError("");
    try {
      const loaded = await fetchAssignment(keyword);
      if (!loaded) {
        setLoadError("这份作业找不到了，请确认 ID 是否正确");
        return;
      }
      setAssignment(loaded);
    } catch (err) {
      setLoadError(err instanceof ApiError ? err.message : "作业加载失败，请稍后再试");
    } finally {
      setLoading(false);
    }
  }, []);

  // 有作业列表接口时自动拉取并打开第一份；失败则保留手动输入 ID 的兜底路径
  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const rows = await fetchAssignments();
        if (cancelled) return;
        setAssignmentList(rows);
        const first = rows[0];
        if (first) {
          setAssignmentId(first.id);
          await loadAssignment(first.id);
        } else {
          await loadAssignment(DEFAULT_ASSIGNMENT_ID);
        }
      } catch {
        if (!cancelled) await loadAssignment(DEFAULT_ASSIGNMENT_ID);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [loadAssignment]);

  const pollTask = useCallback(async (taskId: string) => {
    try {
      const current = await fetchTask(taskId);
      setTask(current);
      if (current.status === "done" || current.status === "failed") {
        const [loadedResult, loadedDetails] = await Promise.all([
          fetchResult(taskId),
          fetchDetails(taskId),
        ]);
        setResult(loadedResult);
        setDetails(loadedDetails);
        return;
      }
      window.setTimeout(() => void pollTask(taskId), 1200);
    } catch (err) {
      setResultError(err instanceof ApiError ? err.message : "批改结果没加载出来，请稍后再试");
    }
  }, []);

  const handleSubmit = async () => {
    if (!assignment) return;
    setSubmitting(true);
    setSubmitError("");
    setSubmitErrorTone("danger");
    try {
      const submission = await submitAnswers(
        assignment.id,
        answers,
        idempotencyKey.current,
      );
      idempotencyKey.current = newIdempotencyKey();
      setTask(null);
      setResult(null);
      setDetails(null);
      setResultError("");
      await pollTask(submission.grading_task_id);
    } catch (err) {
      if (err instanceof ApiError && err.code === 30001) {
        setSubmitError("这次作答已经提交过了，没有重复判分");
        setSubmitErrorTone("warning");
      } else {
        setSubmitError(err instanceof ApiError ? err.message : "提交没成功，请稍后再试");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const running = Boolean(task) && task?.status !== "done" && task?.status !== "failed";

  return (
    <AppShell
      title="作业与批改"
      subtitle="提交作答，看清每一步是怎么判的"
      icon={<ClipboardCheck className="h-5 w-5" />}
    >
      <div className="grid gap-5">
        <Card
          title="选择作业"
          description="从作业列表里选一份，或填写老师给的作业 ID"
          extra={
            assignmentList.length > 0 ? (
              <Badge tone="info">共 {assignmentList.length} 份作业</Badge>
            ) : (
              <Badge tone="warning">手动输入 ID</Badge>
            )
          }
        >
          {assignmentList.length > 0 ? (
            <div className="mb-4">
              <Field label="作业列表" hint="选择后自动打开，不含标准答案。">
                <Select
                  aria-label="作业列表"
                  value={assignmentList.some((row) => row.id === assignmentId) ? assignmentId : ""}
                  onChange={(event) => {
                    setAssignmentId(event.target.value);
                    void loadAssignment(event.target.value);
                  }}
                >
                  {!assignmentList.some((row) => row.id === assignmentId) ? (
                    <option value="">自定义作业 ID</option>
                  ) : null}
                  {assignmentList.map((row) => (
                    <option key={row.id} value={row.id}>
                      {row.title} · {row.item_count} 题 / {row.full_score} 分
                    </option>
                  ))}
                </Select>
              </Field>
            </div>
          ) : (
            <div className="mb-4 flex items-start gap-2 rounded-md border border-info/25 bg-info-soft px-4 py-3">
              <Info aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-info" />
              <p className="text-sm text-fg/80">
                暂时没取到作业列表，可以直接填写老师给的作业 ID（mock 模式已预填演示作业）。
              </p>
            </div>
          )}
          <div className="flex flex-wrap items-end gap-3">
            <div className="min-w-56 flex-1">
              <Field label="作业 ID" hint="填老师给的作业 ID；也可以从上方列表选择。">
                <TextInput
                  value={assignmentId}
                  placeholder="例如：assign-mock-001"
                  onChange={(event) => setAssignmentId(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") void loadAssignment(assignmentId);
                  }}
                />
              </Field>
            </div>
            <Button onClick={() => void loadAssignment(assignmentId)} loading={loading}>
              打开作业
            </Button>
          </div>

          {loadError ? (
            <div className="mt-4">
              <ErrorState
                title="作业没打开"
                message={loadError}
                action={
                  <Button size="sm" variant="soft" onClick={() => void loadAssignment(assignmentId)}>
                    重试
                  </Button>
                }
              />
            </div>
          ) : null}
        </Card>

        {loading ? (
          <CardSkeleton lines={5} />
        ) : null}

        {!loading && assignment ? (
          <AssignmentForm
            assignment={assignment}
            answers={answers}
            submitting={submitting}
            error={submitError}
            errorTone={submitErrorTone}
            onChange={(itemNo, value) =>
              setAnswers((prev) => ({ ...prev, [String(itemNo)]: value }))
            }
            onSubmit={() => void handleSubmit()}
          />
        ) : null}

        {running ? (
          <Card
            title="正在批改"
            description="客观题马上就好，主观题要等模型给参考分。"
            extra={<Badge tone="warning">批改中</Badge>}
          >
            <Progress value={task?.progress ?? 0} label="批改进度" />
          </Card>
        ) : null}

        {resultError ? (
          <ErrorState title="批改结果没加载出来" message={resultError} />
        ) : null}

        {result ? <GradingResultPanel result={result} /> : null}

        {details ? <GradingDetailsPanel details={details} showHistory /> : null}

        {!result && !running && !resultError && assignment ? (
          <Card title="批改反馈">
            <EmptyState
              icon={<ClipboardList className="h-5 w-5" />}
              title="还没有批改结果"
              description="提交作答后，这里会显示总分、每道题的得分和依据，以及逐步的评分要点。"
            />
          </Card>
        ) : null}
      </div>
    </AppShell>
  );
}
