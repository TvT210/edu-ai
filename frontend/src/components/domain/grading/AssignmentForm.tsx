"use client";

import { Badge, Button, Card, Field, TextArea, TextInput } from "@/components/ui";
import type { AssignmentItemOut, AssignmentOut } from "@/lib/types";

import { answerKind, questionTypeLabel } from "./gradingMeta";

/**
 * 作答表单。
 *
 * 按题型渲染控件：单选/多选用按钮组，数值填空与填空用输入框，主观题用文本域。
 * 作答值统一存成 `{"题号": "作答"}`，提交时原样发给后端。
 */
export function AssignmentForm({
  assignment,
  answers,
  onChange,
  onSubmit,
  submitting,
  error,
}: {
  assignment: AssignmentOut;
  answers: Record<string, string>;
  onChange: (itemNo: number, value: string) => void;
  onSubmit: () => void;
  submitting: boolean;
  error: string;
}) {
  const setSingle = (itemNo: number, value: string) => onChange(itemNo, value);

  const toggleMulti = (itemNo: number, key: string) => {
    const current = answers[String(itemNo)] ?? "";
    const picked = current.split(",").filter(Boolean);
    const next = picked.includes(key)
      ? picked.filter((item) => item !== key)
      : [...picked, key];
    // 保持选项原有的先后顺序，读起来更顺
    const ordered = (assignment.items.find((item) => item.item_no === itemNo)?.options ?? [])
      .map((option) => option.key)
      .filter((optionKey) => next.includes(optionKey));
    onChange(itemNo, ordered.join(","));
  };

  const renderItem = (item: AssignmentItemOut) => {
    const kind = answerKind(item.question_type);
    const value = answers[String(item.item_no)] ?? "";
    const picked = value.split(",").filter(Boolean);

    return (
      <li key={item.item_no} className="rounded-card border border-surface-line bg-white px-4 py-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-base font-semibold text-ink">第 {item.item_no} 题</span>
          <Badge tone="brand">{questionTypeLabel(item.question_type)}</Badge>
          <Badge tone="muted">{item.full_score} 分</Badge>
          {item.knowledge_point ? (
            <Badge tone="muted">知识点 {item.knowledge_point}</Badge>
          ) : null}
        </div>

        <p className="mt-2 text-base leading-relaxed text-ink">{item.stem}</p>

        <div className="mt-3">
          {kind === "choice" || kind === "multi" ? (
            <div className="flex flex-wrap gap-2">
              {(item.options ?? []).map((option) => {
                const active = kind === "multi" ? picked.includes(option.key) : value === option.key;
                return (
                  <button
                    key={option.key}
                    type="button"
                    aria-pressed={active}
                    onClick={() =>
                      kind === "multi"
                        ? toggleMulti(item.item_no, option.key)
                        : setSingle(item.item_no, option.key)
                    }
                    className={`tap rounded-pill border px-4 py-2 text-base transition-colors ${
                      active
                        ? "border-brand bg-brand text-white"
                        : "border-surface-line bg-white text-ink hover:border-brand/40"
                    }`}
                  >
                    {option.key}. {option.text}
                  </button>
                );
              })}
            </div>
          ) : null}

          {kind === "number" || kind === "text" ? (
            <Field label="我的答案">
              <TextInput
                type={kind === "number" ? "text" : "text"}
                inputMode={kind === "number" ? "decimal" : "text"}
                value={value}
                placeholder={kind === "number" ? "填一个数" : "填答案"}
                onChange={(event) => onChange(item.item_no, event.target.value)}
              />
            </Field>
          ) : null}

          {kind === "long" ? (
            <Field label="我的解答" hint="把解题过程写清楚，判分才看得出你的思路">
              <TextArea
                value={value}
                rows={6}
                placeholder="写下你的解答过程"
                onChange={(event) => onChange(item.item_no, event.target.value)}
              />
            </Field>
          ) : null}
        </div>
      </li>
    );
  };

  return (
    <Card
      title={assignment.title}
      extra={
        <div className="flex items-center gap-2">
          <Badge tone="muted">{assignment.subject}</Badge>
          <Badge tone="brand">满分 {assignment.full_score} 分</Badge>
        </div>
      }
    >
      <ul className="space-y-3">{assignment.items.map(renderItem)}</ul>

      {error ? (
        <p className="mt-4 rounded-card bg-rose-50 px-4 py-3 text-base text-rose-700">{error}</p>
      ) : null}

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <Button onClick={onSubmit} loading={submitting}>
          提交并批改
        </Button>
        <span className="text-sm text-slate-500">
          提交后由系统批改，主观题分数要等老师复核才算正式成绩
        </span>
      </div>
    </Card>
  );
}
