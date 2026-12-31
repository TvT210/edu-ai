"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { AssignmentForm } from "@/components/domain/grading/AssignmentForm";
import { GradingDetailsPanel } from "@/components/domain/grading/GradingDetailsPanel";
import { GradingResultPanel } from "@/components/domain/grading/GradingResultPanel";
import { newIdempotencyKey } from "@/components/domain/grading/gradingMeta";
import { PageShell } from "@/components/domain/shell/PageShell";
import {
  Badge,
  Button,
  Card,
  CardSkeleton,
  ErrorState,
  Field,
  Progress,
  TextInput,
} from "@/components/ui";
import { ApiError, USE_MOCK } from "@/lib/api";
import type {
  AssignmentOut,
  GradingDetailsOut,
  GradingResultOut,
  GradingTaskOut,
} from "@/lib/types";

import {
  fetchAssignment,
  fetchDetails,
  fetchResult,
  fetchTask,
  submitAnswers,
} from "@/components/domain/grading/gradingApi";

/**
 * mock 模式下的演示作业 ID。
 *
 * 真实后端目前只有 `GET /assignments/{id}`，没有"作业列表"接口，
 * 所以页面上让用户自己填 ID，不假装有列表接口。
 * mock 模式下后端会忽略 ID 直接返回演示作业，这里预填省一步操作。
 */
const MOCK_ASSIGNMENT_ID = "assign-mock-001";

export default function AssignmentsPage() {
  const [assignmentId, setAssignmentId] = useState(MOCK_ASSIGNMENT_ID);
  const [assignment, setAssignment] = useState<AssignmentOut | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState("");

  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");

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

  // mock 模式下自动打开演示作业；真实后端没有作业列表接口，等用户自己填 ID
  useEffect(() => {
    if (USE_MOCK) void loadAssignment(MOCK_ASSIGNMENT_ID);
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
      } else {
        setSubmitError(err instanceof ApiError ? err.message : "提交没成功，请稍后再试");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const running = Boolean(task) && task?.status !== "done" && task?.status !== "failed";

  return (
    <PageShell title="作业与批改" subtitle="提交作答，看清每一步是怎么判的" icon="📝">
      <Card
        title="选择作业"
        extra={<Badge tone="muted">后端暂未提供作业列表接口</Badge>}
      >
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-56 flex-1">
            <Field
              label="作业 ID"
              hint="真实后端目前只有单个作业查询接口，这里填老师给的作业 ID；mock 模式已预填演示作业。"
            >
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
        <div className="mt-5">
          <CardSkeleton lines={5} />
        </div>
      ) : null}

      {!loading && assignment ? (
        <div className="mt-5">
          <AssignmentForm
            assignment={assignment}
            answers={answers}
            submitting={submitting}
            error={submitError}
            onChange={(itemNo, value) =>
              setAnswers((prev) => ({ ...prev, [String(itemNo)]: value }))
            }
            onSubmit={() => void handleSubmit()}
          />
        </div>
      ) : null}

      {running ? (
        <Card className="mt-5" title="正在批改">
          <Progress value={task?.progress ?? 0} label="批改进度" />
          <p className="mt-2 text-sm text-slate-500">客观题马上就好，主观题要等模型给参考分。</p>
        </Card>
      ) : null}

      {resultError ? (
        <div className="mt-5">
          <ErrorState title="批改结果没加载出来" message={resultError} />
        </div>
      ) : null}

      {result ? (
        <div className="mt-5">
          <GradingResultPanel result={result} />
        </div>
      ) : null}

      {details ? (
        <div className="mt-5">
          <GradingDetailsPanel details={details} showHistory />
        </div>
      ) : null}

      {!result && !running && !resultError && assignment ? (
        <div className="mt-5">
          <Card title="批改反馈">
            <p className="text-base text-slate-500">
              提交作答后，这里会显示总分、每道题的得分和依据，以及逐步的评分要点。
            </p>
          </Card>
        </div>
      ) : null}
    </PageShell>
  );
}
