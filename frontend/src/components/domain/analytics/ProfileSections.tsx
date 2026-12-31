"use client";

import { Badge, Card, EmptyState } from "@/components/ui";
import type { MasteryItemOut, ProfileOut } from "@/lib/types";

import { toPercent } from "./masteryMeta";

/** 知识点小标签：优势 / 薄弱区块里用。 */
function PointChip({ item, tone }: { item: MasteryItemOut; tone: "ok" | "warn" }) {
  const percent = toPercent(item.mastery);
  return (
    <li className="flex items-center justify-between gap-3 rounded-tile border border-surface-line bg-white px-3 py-2">
      <span className="text-base text-ink">{item.knowledge_point}</span>
      <Badge tone={tone}>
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
      <Card title="我的优势">
        {profile.strengths.length ? (
          <ul className="space-y-2">
            {profile.strengths.map((item) => (
              <PointChip key={item.knowledge_point} item={item} tone="ok" />
            ))}
          </ul>
        ) : (
          <EmptyState icon="🌤️" title="还没有足够的数据" description="多练几道题，优势就会显示在这里。" />
        )}
      </Card>

      <Card title="需要加强">
        {profile.weaknesses.length ? (
          <ul className="space-y-2">
            {profile.weaknesses.map((item) => (
              <PointChip key={item.knowledge_point} item={item} tone="warn" />
            ))}
          </ul>
        ) : (
          <EmptyState icon="🎯" title="暂时没有明显的薄弱点" description="保持现在的节奏就好。" />
        )}
      </Card>

      <Card title="学习建议" className="sm:col-span-2">
        {profile.suggestions.length ? (
          <ul className="space-y-2">
            {profile.suggestions.map((text) => (
              <li
                key={text}
                className="rounded-tile border border-surface-line bg-brand-soft px-3 py-2 text-base text-ink"
              >
                {text}
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState
            icon="💡"
            title="暂时没有建议"
            description="等积累一些学习记录后，系统会给出针对性的练习建议。"
          />
        )}
      </Card>
    </div>
  );
}
