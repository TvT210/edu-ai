"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  ClipboardList,
  RefreshCw,
  School,
  ShieldCheck,
  Users,
} from "lucide-react";

import { ErrorDistribution, type ErrorDimension } from "@/components/domain/analytics/ErrorDistribution";
import {
  InterventionForm,
  InterventionList,
  type InterventionInput,
} from "@/components/domain/analytics/InterventionPanel";
import {
  errorMessage,
  isSampleInsufficient,
  sampleInsufficientText,
  toPercent,
} from "@/components/domain/analytics/masteryMeta";
import { WeakPointsTable, type WeakPoint } from "@/components/domain/analytics/WeakPointsTable";
import { AppShell } from "@/components/domain/shell/AppShell";
import {
  Badge,
  Button,
  Card,
  CardSkeleton,
  ErrorState,
  Field,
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
    <AppShell
      title="班级看板"
      subtitle="面向任课教师，不做排名公示"
      icon={<School className="h-5 w-5" />}
      actions={
        <div className="flex flex-wrap items-end gap-3">
          <Field label="班级">
            <TextInput
              className="w-40"
              value={classId}
              onChange={(event) => setClassId(event.target.value)}
            />
          </Field>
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
            onClick={() => void load(classId, subject)}
            loading={loading}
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
              <p className="text-base font-semibold text-fg">只看班级整体</p>
              <Badge tone="primary" size="sm">
                教师视角
              </Badge>
            </div>
            <p className="mt-1 text-base text-muted">
              本看板只给任课教师看，展示的是
              <span className="font-medium text-fg">班级平均掌握度、薄弱知识点和错因分布</span>
              ；不提供班级排名，也不展示学生个人分数列表。
            </p>
          </div>
        </div>
      </Card>

      {loading ? (
        <div className="space-y-4">
          <CardSkeleton lines={2} />
          <CardSkeleton lines={4} />
        </div>
      ) : sampleInsufficient ? (
        <Card title="班级学情">
          <div className="rounded-md border border-warning/25 bg-warning-soft px-5 py-4">
            <p className="text-base font-semibold text-fg">样本不足，暂时算不出班级学情</p>
            <p className="mt-1 text-base text-fg">{sampleInsufficientText(subject)}</p>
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
          <Card
            title={`班级概览 · ${subject}`}
            description="平均掌握度只做整体参考，不按学生排名"
          >
            <div className="flex flex-wrap items-center gap-6">
              <ProgressRing
                value={toPercent(mastery?.average_mastery ?? 0) ?? 0}
                label="班级平均掌握度"
                tone="primary"
                size={120}
              />
              <div className="grid min-w-[16rem] flex-1 grid-cols-2 gap-3">
                <StatCard
                  label="参与统计的学生"
                  value={mastery?.student_count ?? 0}
                  unit="人"
                  tone="info"
                  icon={<Users className="h-4 w-4" />}
                />
                <StatCard
                  label="错题总数"
                  value={errors?.total ?? 0}
                  unit="题"
                  tone="warning"
                  icon={<ClipboardList className="h-4 w-4" />}
                />
              </div>
            </div>
          </Card>

          <Card
            title="薄弱知识点 Top-N"
            description="按班级平均掌握度从低到高挑出，只到知识点粒度"
            extra={<Badge tone="warning">优先安排讲评</Badge>}
          >
            <WeakPointsTable weakPoints={weakPoints} />
          </Card>

          <Card title="错因分布" description="按错因维度统计，不展开到学生个人">
            <ErrorDistribution
              dimensions={errors?.dimensions ?? []}
              total={errors?.total ?? 0}
            />
          </Card>

          <Card title="干预建议" description="建议经教师确认后下发并留痕">
            <InterventionList items={interventions} />
            <div className="mt-5 border-t border-line pt-5">
              <h3 className="mb-3 text-base font-semibold text-fg">新建建议（写入即确认）</h3>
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
    </AppShell>
  );
}
