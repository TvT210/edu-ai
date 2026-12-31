"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { MasteryList } from "@/components/domain/analytics/MasteryList";
import { ProfileSections } from "@/components/domain/analytics/ProfileSections";
import {
  errorMessage,
  isSampleInsufficient,
  sampleInsufficientText,
} from "@/components/domain/analytics/masteryMeta";
import { PageShell } from "@/components/domain/shell/PageShell";
import {
  Badge,
  Button,
  Card,
  CardSkeleton,
  EmptyState,
  ErrorState,
} from "@/components/ui";
import { api } from "@/lib/api";
import { useSession } from "@/lib/session";
import type { MasteryOut, ProfileOut } from "@/lib/types";

const SUBJECTS = ["数学", "英语", "物理", "化学"];

/**
 * 我的学情（学生）。
 *
 * 只面向本人：展示自己的掌握度、趋势和练习建议，
 * **不做排名**，也不显示任何同学的分数或名次。
 */
export default function AnalyticsPage() {
  const { session } = useSession();
  const [subject, setSubject] = useState(SUBJECTS[0]);

  const [mastery, setMastery] = useState<MasteryOut | null>(null);
  const [profile, setProfile] = useState<ProfileOut | null>(null);
  const [masteryError, setMasteryError] = useState<unknown>(null);
  const [profileError, setProfileError] = useState<unknown>(null);
  const [loadingMastery, setLoadingMastery] = useState(true);
  const [loadingProfile, setLoadingProfile] = useState(true);
  const requestSeq = useRef(0);

  const load = useCallback(async (nextSubject: string, studentId: string) => {
    // 切换学科时旧请求可能后到，用序号把过期结果丢掉，避免新旧数据混在一起
    const requestId = ++requestSeq.current;
    const query = `subject=${encodeURIComponent(nextSubject)}&student_id=${encodeURIComponent(studentId)}`;

    setLoadingMastery(true);
    setMasteryError(null);
    try {
      const data = await api.get<MasteryOut>(`/api/v1/students/me/mastery?${query}`);
      if (requestId !== requestSeq.current) return;
      setMastery(data);
    } catch (err) {
      if (requestId !== requestSeq.current) return;
      setMastery(null);
      setMasteryError(err);
    } finally {
      if (requestId === requestSeq.current) setLoadingMastery(false);
    }

    setLoadingProfile(true);
    setProfileError(null);
    try {
      const data = await api.get<ProfileOut>(`/api/v1/students/me/profile?${query}`);
      if (requestId !== requestSeq.current) return;
      setProfile(data);
    } catch (err) {
      if (requestId !== requestSeq.current) return;
      setProfile(null);
      setProfileError(err);
    } finally {
      if (requestId === requestSeq.current) setLoadingProfile(false);
    }
  }, []);

  useEffect(() => {
    void load(subject, session.userId);
  }, [load, subject, session.userId]);

  const sampleInsufficient = isSampleInsufficient(masteryError);

  return (
    <PageShell
      title="我的学情"
      subtitle="只面向本人，不做排名"
      icon="📈"
      actions={
        <div className="flex flex-wrap items-center gap-2">
          {SUBJECTS.map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => setSubject(item)}
              className={`rounded-pill px-4 py-2 text-base transition-colors ${
                item === subject
                  ? "bg-brand text-white shadow-press"
                  : "border border-surface-line bg-white text-slate-600 hover:bg-brand-soft"
              }`}
            >
              {item}
            </button>
          ))}
        </div>
      }
    >
      <Card className="mb-5">
        <p className="text-base text-slate-600">
          这份学情只给你自己看：系统只统计你自己的作答记录，
          <span className="font-medium text-ink">不做班级排名，也不显示同学的分数</span>。
          样本量越多，掌握度越可信。
        </p>
      </Card>

      <Card
        title={`知识点掌握度 · ${subject}`}
        extra={
          mastery ? <Badge tone="brand">共 {mastery.sample_size} 条作答</Badge> : null
        }
      >
        {loadingMastery ? (
          <CardSkeleton lines={4} />
        ) : sampleInsufficient ? (
          <div className="rounded-card border border-amber-200 bg-amber-50 px-5 py-4">
            <p className="text-base font-semibold text-amber-700">样本不足，暂不计算掌握度</p>
            <p className="mt-1 text-base text-amber-700">
              {sampleInsufficientText(subject)}
            </p>
            <div className="mt-3">
              <Button size="sm" variant="soft" onClick={() => void load(subject, session.userId)}>
                重新检查
              </Button>
            </div>
          </div>
        ) : masteryError ? (
          <ErrorState
            title="学情数据没取到"
            message={errorMessage(masteryError, "网络好像有点问题，稍后再试试。")}
            action={
              <Button size="sm" variant="soft" onClick={() => void load(subject, session.userId)}>
                重试
              </Button>
            }
          />
        ) : mastery && mastery.items.length ? (
          <MasteryList items={mastery.items} />
        ) : (
          <EmptyState
            icon="🌱"
            title="这个学科还没有学习记录"
            description="做完几道题、提交一次作业，这里就会长出你的掌握度。"
          />
        )}
      </Card>

      <Card className="mt-5" title={`学习画像 · ${subject}`}>
        {loadingProfile ? (
          <CardSkeleton lines={3} />
        ) : profileError ? (
          <ErrorState
            title="画像没取到"
            message={errorMessage(profileError, "网络好像有点问题，稍后再试试。")}
            action={
              <Button size="sm" variant="soft" onClick={() => void load(subject, session.userId)}>
                重试
              </Button>
            }
          />
        ) : profile ? (
          <ProfileSections profile={profile} />
        ) : (
          <EmptyState icon="💡" title="暂时没有画像" description="多练几道题，建议就会出来。" />
        )}
      </Card>
    </PageShell>
  );
}
