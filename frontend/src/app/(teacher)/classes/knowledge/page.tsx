"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { BrainCircuit, RefreshCw, ShieldCheck } from "lucide-react";

import { ClassMatrixPanel } from "@/components/domain/knowledge/ClassMatrixPanel";
import {
  errorMessage,
  isSampleInsufficient,
  sampleInsufficientText,
} from "@/components/domain/knowledge/knowledgeMeta";
import type { ClassMatrixOut } from "@/components/domain/knowledge/types";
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
  TextInput,
} from "@/components/ui";
import { api } from "@/lib/api";

const SUBJECTS = ["数学", "英语", "物理", "化学"];

/**
 * 班级知识矩阵（教师）。
 *
 * 隐私红线：只给**班级整体**——覆盖率、平均掌握度、薄弱知识点 Top-N、错因分布；
 * **不做班级排名**，也不出现学生个人分数列表。
 */
export default function TeacherKnowledgePage() {
  const [classId, setClassId] = useState("class-01");
  const [subject, setSubject] = useState(SUBJECTS[0]);

  const [data, setData] = useState<ClassMatrixOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const requestSeq = useRef(0);

  const load = useCallback(async (targetClassId: string, targetSubject: string) => {
    // 切换班级/学科时旧请求可能后到，用序号把过期结果丢掉
    const requestId = ++requestSeq.current;
    setLoading(true);
    setError(null);
    try {
      const result = await api.get<ClassMatrixOut>(
        `/api/v1/knowledge/class-matrix?class_id=${encodeURIComponent(targetClassId)}&subject=${encodeURIComponent(targetSubject)}`,
      );
      if (requestId !== requestSeq.current) return;
      setData(result);
    } catch (err) {
      if (requestId !== requestSeq.current) return;
      setData(null);
      setError(err);
    } finally {
      if (requestId === requestSeq.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load(classId, subject);
  }, [load, classId, subject]);

  const sampleInsufficient = isSampleInsufficient(error);

  return (
    <AppShell
      title="班级知识矩阵"
      subtitle="面向任课教师，不做排名公示"
      icon={<BrainCircuit className="h-5 w-5" />}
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
              这里给的是
              <span className="font-medium text-fg">
                知识点覆盖率、平均掌握度、薄弱知识点和错因分布
              </span>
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
        <Card title="班级知识矩阵">
          <div className="rounded-md border border-warning/25 bg-warning-soft px-5 py-4">
            <p className="text-base font-semibold text-fg">样本不足，暂时算不出班级矩阵</p>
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
          title="班级矩阵没取到"
          message={errorMessage(error, "网络好像有点问题，稍后再试试。")}
          action={
            <Button size="sm" variant="soft" onClick={() => void load(classId, subject)}>
              重试
            </Button>
          }
        />
      ) : data ? (
        <ClassMatrixPanel data={data} />
      ) : (
        <EmptyState
          icon={<BrainCircuit className="h-5 w-5" />}
          title="还没有班级矩阵数据"
          description="等学习事件上报之后，这里会显示班级知识覆盖情况。"
        />
      )}
    </AppShell>
  );
}
