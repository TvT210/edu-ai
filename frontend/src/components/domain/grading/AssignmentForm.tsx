"use client";

import { AlertTriangle, CheckCircle2 } from "lucide-react";

import { MathText } from "@/components/domain/math/MathText";
import {
  Badge,
  Button,
  Card,
  Chip,
  ErrorState,
  Field,
  TextArea,
  TextInput,
} from "@/components/ui";
import type { AssignmentItemOut, AssignmentOut } from "@/lib/types";

import { answerKind, questionTypeLabel } from "./gradingMeta";

/**
 * 作答表单。
 *
 * 按题型渲染控件：单选/多选用可选项胶囊，数值填空与填空用输入框，主观题用文本域。
 * 作答值统一存成 `{"题号": "作答"}`，提交时原样发给后端。
 */
export function AssignmentForm({
  assignment,
  answers,
  onChange,
  onSubmit,
  submitting,
  error,
  errorTone = "danger",
}: {
  assignment: AssignmentOut;
  answers: Record<string, string>;
  onChange: (itemNo: number, value: string) => void;
  onSubmit: () => void;
  submitting: boolean;
  error: string;
  /** 重复提交（幂等命中）不算失败，用提示色区分。 */
  errorTone?: "danger" | "warning";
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
      <li
        key={item.item_no}
        className="rounded-lg border border-line bg-surface p-4 shadow-soft"
      >
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-base font-semibold text-fg">第 {item.item_no} 题</span>
          <Badge tone="primary">{questionTypeLabel(item.question_type)}</Badge>
          <Badge>{item.full_score} 分</Badge>
          {item.knowledge_point ? (
            <Badge tone="info">知识点 {item.knowledge_point}</Badge>
          ) : null}
        </div>

        <p className="mt-2 text-base leading-relaxed text-fg">
          <MathText text={item.stem} />
        </p>

        <div className="mt-3">
          {kind === "choice" || kind === "multi" ? (
            <div className="flex flex-wrap gap-2">
              {(item.options ?? []).map((option) => {
                const active = kind === "multi" ? picked.includes(option.key) : value === option.key;
                return (
                  <Chip
                    key={option.key}
                    active={active}
                    onClick={() =>
                      kind === "multi"
                        ? toggleMulti(item.item_no, option.key)
                        : setSingle(item.item_no, option.key)
                    }
                  >
                    {option.key}. {option.text}
                  </Chip>
                );
              })}
            </div>
          ) : null}

          {kind === "number" || kind === "text" ? (
            <Field label="我的答案">
              <TextInput
                type="text"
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
      description={`${assignment.subject} · 共 ${assignment.items.length} 题 · 满分 ${assignment.full_score} 分`}
      extra={
        <div className="flex items-center gap-2">
          <Badge>{assignment.subject}</Badge>
          <Badge tone="primary">满分 {assignment.full_score} 分</Badge>
        </div>
      }
    >
      <ul className="grid gap-3">{assignment.items.map(renderItem)}</ul>

      {error ? (
        <div className="mt-4">
          {errorTone === "warning" ? (
            <div
              role="alert"
              className="enter flex items-start gap-3 rounded-lg border border-warning/25 bg-warning-soft px-4 py-3"
            >
              <AlertTriangle aria-hidden className="mt-0.5 h-5 w-5 shrink-0 text-warning" />
              <div className="min-w-0">
                <p className="text-base font-semibold text-fg">重复提交</p>
                <p className="mt-1 text-base text-fg/80">{error}</p>
              </div>
            </div>
          ) : (
            <ErrorState title="提交没成功" message={error} />
          )}
        </div>
      ) : null}

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <Button onClick={onSubmit} loading={submitting} icon={<CheckCircle2 className="h-4 w-4" />}>
          提交并批改
        </Button>
        <span className="text-sm text-muted">
          提交后由系统批改，主观题分数要等老师复核才算正式成绩
        </span>
      </div>
    </Card>
  );
}
