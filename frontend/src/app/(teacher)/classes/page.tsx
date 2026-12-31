"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { ErrorDistribution, type ErrorDimension } from "@/components/domain/analytics/ErrorDistribution";
import {
  InterventionForm,
  InterventionList,
  type InterventionInput,
} from "@/components/domain/analytics/InterventionPanel";
import { errorMessage, isSampleInsufficient, sampleInsufficientText, toPercent } from "@/components/domain/analytics/masteryMeta";
import { WeakPointsTable, type WeakPoint } from "@/components/domain/analytics/WeakPointsTable";
import { PageShell } from "@/components/domain/shell/PageShell";
import {
  Badge,
  Button,
  Card,
  CardSkeleton,
  ErrorState,
  ProgressRing,
  Select,
  StatCard,
  TextInput,
} from "@/components/ui";
import { api } from "@/lib/api";
import { useSession } from "@/lib/session";
import type { ClassErrorsOut, ClassMasteryOut, InterventionOut } from "@/lib/types";

const SUBJECTS = ["数学", "英语", "物理", "化学"];

/** 真实接口的 weak_points 用 student_count，演示数据用 samples，这里两种都接住。 */
type ClassMasteryPayload = Omit<ClassMasteryOut, "weak_points"> & {
  weak_points: WeakPoint[];
};

type ClassErrorsPayload = Omit<ClassErrorsOut, "dimensions"> & {
  dimensions: ErrorDimension[];
};

/**
 * 班级学情看板（教师）。
 *
 * 隐私红线：只给任课教师看**班级平均、薄弱知识点、错因分布**，
 * 不做班级排名，也不展示学生个人分数列表。
 */
export default function ClassesPage() {
  const { session } = useSession();
  const [classId, setClassId] = useState("class-01");
  const [subject, setSubject] = useState(SUBJECTS[0]);

  const [mastery, setMastery] = useState<ClassMasteryPayload | null>(null);
  const [errors, setErrors] = useState<ClassErrorsPayload | null>(null);
  const [interventions, setInterventions] = useState<InterventionOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);

  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const requestSeq = useRef(0);

  const load = useCallback(async (targetClassId: string, targetSubject: string) => {
    // 切换班级/学科时旧请求可能后到，用序号把过期结果丢掉
    const requestId = ++requestSeq.current;
    const encodedClass = encodeURIComponent(targetClassId);
    const encodedSubject = encodeURIComponent(targetSubject);

    setLoading(true);
    setError(null);
    try {
      const [masteryData, errorsData, interventionData] = await Promise.all([
        api.get<ClassMasteryPayload>(
          `/api/v1/classes/${encodedClass}/mastery?subject=${encodedSubject}&top_n=5`,
        ),
        api.get<ClassErrorsPayload>(
          `/api/v1/classes/${encodedClass}/errors?subject=${encodedSubject}`,
        ),
        api.get<InterventionOut[]>(`/api/v1/classes/${encodedClass}/interventions`),
      ]);
      if (requestId !== requestSeq.current) return;
      setMastery(masteryData);
      setErrors(errorsData);
      setInterventions(interventionData);
    } catch (err) {
      if (requestId !== requestSeq.current) return;
      setError(err);
    } finally {
      if (requestId === requestSeq.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load(classId, subject);
  }, [load, classId, subject]);

  const createIntervention = async (input: InterventionInput) => {
    setSubmitting(true);
    setFormError("");
    try {
      await api.post<InterventionOut>(
        `/api/v1/classes/${encodeURIComponent(classId)}/interventions`,
        {
          knowledge_point: input.knowledge_point,
          suggestion: input.suggestion,
          confirmed_by: input.confirmed_by,
        },
      );
      const list = await api.get<InterventionOut[]>(
        `/api/v1/classes/${encodeURIComponent(classId)}/interventions`,
      );
      setInterventions(list);
    } catch (err) {
      setFormError(errorMessage(err, "建议没能保存，请稍后再试"));
    } finally {
      setSubmitting(false);
    }
  };

  const sampleInsufficient = isSampleInsufficient(error);
  const weakPoints = mastery?.weak_points ?? [];

  return (
    <PageShell
      title="班级看板"
      subtitle="面向任课教师，不做排名公示"
      icon="🏫"
      actions={
        <div className="flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1 text-sm text-slate-500">
            班级
            <TextInput
              className="w-40"
              value={classId}
              onChange={(event) => setClassId(event.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1 text-sm text-slate-500">
            学科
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
          </label>
          <Button variant="soft" onClick={() => void load(classId, subject)} loading={loading}>
            刷新
          </Button>
        </div>
      }
    >
      <Card className="mb-5">
        <p className="text-base text-slate-600">
          本看板只给任课教师看，展示的是
          <span className="font-medium text-ink">班级平均掌握度、薄弱知识点和错因分布</span>
          ；不提供班级排名，也不展示学生个人分数列表。
        </p>
      </Card>

      {loading ? (
        <div className="space-y-4">
          <CardSkeleton lines={2} />
          <CardSkeleton lines={4} />
        </div>
      ) : sampleInsufficient ? (
        <Card title="班级学情">
          <div className="rounded-card border border-amber-200 bg-amber-50 px-5 py-4">
            <p className="text-base font-semibold text-amber-700">样本不足，暂时算不出班级学情</p>
            <p className="mt-1 text-base text-amber-700">
              {sampleInsufficientText(subject)}
            </p>
            <div className="mt-3">
              <Button size="sm" variant="soft" onClick={() => void load(classId, subject)}>
                重新检查
              </Button>
            </div>
          </div>
        </Card>
      ) : error ? (
        <ErrorState
          title="班级数据没取到"
          message={errorMessage(error, "网络好像有点问题，稍后再试试。")}
          action={
            <Button size="sm" variant="soft" onClick={() => void load(classId, subject)}>
              重试
            </Button>
          }
        />
      ) : (
        <div className="space-y-5">
          <Card title={`班级概览 · ${subject}`}>
            <div className="flex flex-wrap items-center gap-6">
              <ProgressRing
                value={toPercent(mastery?.average_mastery ?? 0) ?? 0}
                label="班级平均掌握度"
                tone="blue"
              />
              <div className="grid flex-1 grid-cols-2 gap-3">
                <StatCard label="参与统计的学生" value={mastery?.student_count ?? 0} unit="人" tone="green" />
                <StatCard label="错题总数" value={errors?.total ?? 0} unit="题" tone="orange" />
              </div>
            </div>
          </Card>

          <Card title="薄弱知识点 Top-N" extra={<Badge tone="warn">优先安排讲评</Badge>}>
            <WeakPointsTable weakPoints={weakPoints} />
          </Card>

          <Card title="错因分布">
            <ErrorDistribution
              dimensions={errors?.dimensions ?? []}
              total={errors?.total ?? 0}
            />
          </Card>

          <Card title="干预建议">
            <InterventionList items={interventions} />
            <div className="mt-5 border-t border-surface-line pt-5">
              <h3 className="mb-3 text-lg font-semibold">新建建议（写入即确认）</h3>
              <InterventionForm
                knowledgePoints={weakPoints.map((item) => item.knowledge_point)}
                defaultConfirmedBy={session.name}
                submitting={submitting}
                error={formError}
                onSubmit={(input) => void createIntervention(input)}
              />
            </div>
          </Card>
        </div>
      )}
    </PageShell>
  );
}
