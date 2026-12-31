"use client";

import { useCallback, useEffect, useState } from "react";

import { ErrorBookItem } from "@/components/domain/grading/ErrorBookItem";
import { redoStatus } from "@/components/domain/grading/gradingMeta";
import { PageShell } from "@/components/domain/shell/PageShell";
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
import { ApiError } from "@/lib/api";
import type { ErrorBookItemOut } from "@/lib/types";

import { fetchErrorBook, redoError } from "@/components/domain/grading/gradingApi";

/** 订正状态：与后端一致（待订正 | 订正中 | 已订正）。 */
const STATUS_OPTIONS = [
  { value: "", label: "全部状态" },
  { value: "待订正", label: "待订正" },
  { value: "订正中", label: "订正中" },
  { value: "已订正", label: "已订正" },
];

export default function ErrorBookPage() {
  const [knowledgePoint, setKnowledgePoint] = useState("");
  const [status, setStatus] = useState("");
  const [items, setItems] = useState<ErrorBookItemOut[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [redoFailed, setRedoFailed] = useState("");

  const load = useCallback(async (nextKnowledgePoint: string, nextStatus: string) => {
    setLoading(true);
    setError("");
    try {
      const loaded = await fetchErrorBook({ knowledgePoint: nextKnowledgePoint, status: nextStatus });
      // 后端会按条件过滤；这里再按同一条件过滤一遍，
      // 这样在演示数据（mock）下筛选也能如实反映后端的筛选结果
      const filtered = loaded.filter((item) => {
        if (nextStatus && item.status !== nextStatus) return false;
        if (nextKnowledgePoint && item.knowledge_point !== nextKnowledgePoint) return false;
        return true;
      });
      setItems(filtered);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "错题本加载失败，请稍后再试");
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load("", "");
  }, [load]);

  const applyFilters = async () => {
    await load(knowledgePoint.trim(), status);
  };

  const handleRedo = async (itemId: string, answer: string) => {
    setRedoFailed("");
    try {
      const result = await redoError(itemId, answer);
      // 按请求的错题 ID 同步（而不是按返回体里的 ID），订正状态按判定结果算，
      // 与错题条目里显示的口径保持一致
      const status = redoStatus(result.redo.correct);
      setItems((prev) =>
        prev
          ? prev.map((item) =>
              item.id === itemId
                ? {
                    ...item,
                    status,
                    redo_count: result.error.redo_count || item.redo_count + 1,
                  }
                : item,
            )
          : prev,
      );
      return { correct: result.redo.correct };
    } catch (err) {
      setRedoFailed(err instanceof ApiError ? err.message : "重做没提交上，请稍后再试");
      throw err;
    }
  };

  return (
    <PageShell title="错题本" subtitle="把做错的题再做一遍，直到真的会了" icon="🔁">
      <Card title="筛选">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="知识点" hint="填关键词就能筛出对应的错题">
            <TextInput
              value={knowledgePoint}
              placeholder="例如：二次函数的图像与性质"
              onChange={(event) => setKnowledgePoint(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") void applyFilters();
              }}
            />
          </Field>
          <Field label="订正状态">
            <Select
              value={status}
              onChange={(event) => {
                setStatus(event.target.value);
              }}
            >
              {STATUS_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
          </Field>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Button onClick={() => void applyFilters()} loading={loading}>
            应用筛选
          </Button>
          <Button
            variant="ghost"
            onClick={() => {
              setKnowledgePoint("");
              setStatus("");
              void load("", "");
            }}
          >
            清空条件
          </Button>
          <span className="text-sm text-slate-500">筛选条件会随请求一起发给后端</span>
        </div>
      </Card>

      {redoFailed ? (
        <div className="mt-5">
          <ErrorState title="重做没提交上" message={redoFailed} />
        </div>
      ) : null}

      <Card className="mt-5" title="错题列表">
        {error ? (
          <ErrorState
            title="错题本没加载出来"
            message={error}
            action={
              <Button size="sm" variant="soft" onClick={() => void applyFilters()}>
                重试
              </Button>
            }
          />
        ) : loading ? (
          <div className="space-y-3">
            <CardSkeleton lines={3} />
            <CardSkeleton lines={3} />
          </div>
        ) : items && items.length ? (
          <ul className="space-y-3">
            {items.map((item) => (
              <ErrorBookItem key={item.id} item={item} onRedo={handleRedo} />
            ))}
          </ul>
        ) : (
          <EmptyState
            icon="🎉"
            title={knowledgePoint || status ? "这个条件下没有错题" : "错题本还是空的"}
            description={
              knowledgePoint || status
                ? "换个知识点或状态再看看。"
                : "作业里做错的题会自动收进来，重做一遍就算订正了。"
            }
          />
        )}
      </Card>

      <div className="mt-5 flex flex-wrap items-center gap-2">
        <Badge tone="muted">共 {items?.length ?? 0} 道</Badge>
        <span className="text-sm text-slate-500">答对的题会自动标成「已订正」</span>
      </div>
    </PageShell>
  );
}
