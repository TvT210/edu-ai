"use client";

import { Lightbulb, Sparkles, Target, Trophy } from "lucide-react";

import { Badge, Card, EmptyState } from "@/components/ui";
import type { MasteryItemOut, ProfileOut } from "@/lib/types";

import { toPercent } from "./masteryMeta";

/** 知识点小标签：优势 / 薄弱区块里用。 */
function PointChip({
  item,
  tone,
}: {
  item: MasteryItemOut;
  tone: "success" | "warning";
}) {
  const percent = toPercent(item.mastery);
  return (
    <li className="flex items-center justify-between gap-3 rounded-md border border-line bg-surface-2 px-3 py-2">
      <span className="text-base text-fg">{item.knowledge_point}</span>
      <Badge tone={tone} size="sm">
        {percent === null ? "样本不足" : `${percent}%`}
      </Badge>
    </li>
  );
}

/**
 * 个人画像：优势 / 薄弱 / 建议。
 *
 * 建议由后端规则生成（不是模型自由发挥），所以不挂 AI 角标；
 * 这里只面向本人看，不出现任何排名或同学之间的比较。
 */
export function ProfileSections({ profile }: { profile: ProfileOut }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <Card
        variant="outline"
        padding="sm"
        title={
          <span className="inline-flex items-center gap-2">
            <Trophy aria-hidden className="h-5 w-5 text-success" />
            我的优势
          </span>
        }
      >
        {profile.strengths.length ? (
          <ul className="space-y-2">
            {profile.strengths.map((item) => (
              <PointChip key={item.knowledge_point} item={item} tone="success" />
            ))}
          </ul>
        ) : (
          <EmptyState
            icon={<Trophy className="h-5 w-5" />}
            title="还没有足够的数据"
            description="多练几道题，优势就会显示在这里。"
          />
        )}
      </Card>

      <Card
        variant="outline"
        padding="sm"
        title={
          <span className="inline-flex items-center gap-2">
            <Target aria-hidden className="h-5 w-5 text-warning" />
            需要加强
          </span>
        }
      >
        {profile.weaknesses.length ? (
          <ul className="space-y-2">
            {profile.weaknesses.map((item) => (
              <PointChip key={item.knowledge_point} item={item} tone="warning" />
            ))}
          </ul>
        ) : (
          <EmptyState
            icon={<Target className="h-5 w-5" />}
            title="暂时没有明显的薄弱点"
            description="保持现在的节奏就好。"
          />
        )}
      </Card>

      <Card
        className="sm:col-span-2"
        variant="outline"
        padding="sm"
        title={
          <span className="inline-flex items-center gap-2">
            <Lightbulb aria-hidden className="h-5 w-5 text-primary" />
            学习建议
          </span>
        }
      >
        {profile.suggestions.length ? (
          <ul className="space-y-2">
            {profile.suggestions.map((text) => (
              <li
                key={text}
                className="flex items-start gap-2 rounded-md border border-primary/20 bg-primary-soft px-3 py-2"
              >
                <Sparkles aria-hidden className="mt-1 h-4 w-4 shrink-0 text-primary" />
                <span className="text-base text-fg">{text}</span>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState
            icon={<Lightbulb className="h-5 w-5" />}
            title="暂时没有建议"
            description="等积累一些学习记录后，系统会给出针对性的练习建议。"
          />
        )}
      </Card>
    </div>
  );
}
