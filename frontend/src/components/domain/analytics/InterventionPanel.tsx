"use client";

import { useEffect, useState } from "react";

import { Compass } from "lucide-react";

import { Badge, Button, EmptyState, Field, TextArea, TextInput } from "@/components/ui";
import type { InterventionOut } from "@/lib/types";

export type InterventionInput = {
  knowledge_point: string;
  suggestion: string;
  confirmed_by: string;
};

/** 已下发的干预建议列表：确认人和确认时间都要写清楚，便于追溯。 */
export function InterventionList({ items }: { items: InterventionOut[] }) {
  if (!items.length) {
    return (
      <EmptyState
        icon={<Compass className="h-5 w-5" />}
        title="还没有干预建议"
        description="根据班级掌握度和错因分布给出建议，确认后即可下发并留痕。"
      />
    );
  }

  return (
    <ul className="space-y-3">
      {items.map((item) => (
        <li key={item.id} className="rounded-md border border-line bg-surface-2 px-4 py-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-base font-semibold text-fg">{item.knowledge_point}</p>
            <Badge tone={item.status === "confirmed" ? "success" : "warning"} size="sm">
              {item.status === "confirmed" ? "已确认" : "待确认"}
            </Badge>
          </div>
          <p className="mt-1 text-base text-muted">{item.suggestion}</p>
          <p className="mt-1 text-sm text-subtle">
            确认人：{item.confirmed_by || "未填写"}
            {item.confirmed_at ? ` · ${item.confirmed_at.slice(0, 10)}` : ""}
          </p>
        </li>
      ))}
    </ul>
  );
}

/**
 * 新建干预建议。
 *
 * 后端是"写入即确认"，所以表单必须写清楚是谁确认的（确认人），
 * 不能让一条没有署名的建议直接进班级。
 */
export function InterventionForm({
  knowledgePoints,
  defaultConfirmedBy,
  submitting,
  error,
  onSubmit,
}: {
  knowledgePoints: string[];
  defaultConfirmedBy: string;
  submitting: boolean;
  error: string;
  onSubmit: (input: InterventionInput) => void;
}) {
  const [knowledgePoint, setKnowledgePoint] = useState(knowledgePoints[0] ?? "");
  const [suggestion, setSuggestion] = useState("");
  const [confirmedBy, setConfirmedBy] = useState(defaultConfirmedBy);

  // 薄弱知识点是异步取回来的，取回来后要把下拉框的默认项补上
  useEffect(() => {
    if (!knowledgePoint && knowledgePoints.length) {
      setKnowledgePoint(knowledgePoints[0]);
    }
  }, [knowledgePoint, knowledgePoints]);

  const submit = () => {
    if (!knowledgePoint.trim() || !suggestion.trim() || !confirmedBy.trim()) return;
    onSubmit({
      knowledge_point: knowledgePoint.trim(),
      suggestion: suggestion.trim(),
      confirmed_by: confirmedBy.trim(),
    });
  };

  const disabled =
    submitting || !knowledgePoint.trim() || !suggestion.trim() || !confirmedBy.trim();

  return (
    <div className="space-y-4">
      <Field label="针对的知识点" required>
        <TextInput
          list="class-weak-points"
          value={knowledgePoint}
          placeholder="可以直接输入，或从下拉里选"
          onChange={(event) => setKnowledgePoint(event.target.value)}
        />
        <datalist id="class-weak-points">
          {knowledgePoints.map((item) => (
            <option key={item} value={item} />
          ))}
        </datalist>
      </Field>

      <Field label="建议内容" required hint="写清楚怎么练、练多少，下课后能直接照着做">
        <TextArea
          value={suggestion}
          placeholder="例如：布置 5 道顶点坐标专项练习，下节课集中讲评"
          onChange={(event) => setSuggestion(event.target.value)}
        />
      </Field>

      <Field label="确认人" required hint="后端是写入即确认，这里要写清是谁确认的">
        <TextInput
          value={confirmedBy}
          placeholder="例如：王老师"
          onChange={(event) => setConfirmedBy(event.target.value)}
        />
      </Field>

      {error ? (
        <p role="alert" className="rounded-md border border-danger/25 bg-danger-soft px-3 py-2 text-base text-danger">
          {error}
        </p>
      ) : null}

      <Button onClick={submit} loading={submitting} disabled={disabled}>
        确认并下发建议
      </Button>
    </div>
  );
}
