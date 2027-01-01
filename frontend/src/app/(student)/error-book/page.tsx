"use client";

import { useCallback, useEffect, useState } from "react";

import { NotebookPen, RotateCcw } from "lucide-react";

import { ErrorBookItem } from "@/components/domain/grading/ErrorBookItem";
import { redoStatus } from "@/components/domain/grading/gradingMeta";
import { fetchErrorBook, redoError } from "@/components/domain/grading/gradingApi";
import { AppShell } from "@/components/domain/shell/AppShell";
import {
  Badge,
  Button,
  Card,
  CardSkeleton,
  Chip,
  EmptyState,
  ErrorState,
} from "@/components/ui";
import { ApiError } from "@/lib/api";
import type { ErrorBookItemOut } from "@/lib/types";

/** 订正状态：与后端一致（待订正 | 订正中 | 已订正）。 */
const STATUS_FILTERS = [
  { value: "", label: "全部状态" },
  { value: "待订正", label: "待订正" },
  { value: "订正中", label: "订正中" },
  { value: "已订正", label: "已订正" },
];

export default function ErrorBookPage() {
  const [knowledgePoint, setKnowledgePoint] = useState("");
  const [status, setStatus] = useState("");
  const [knowledgeOptions, setKnowledgeOptions] = useState<string[]>([]);
  const [items, setItems] = useState<ErrorBookItemOut[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [redoFailed, setRedoFailed] = useState("");

  const load = useCallback(
    async (nextKnowledgePoint: string, nextStatus: string, collectOptions = false) => {
      setLoading(true);
      setError("");
      try {
        const loaded = await fetchErrorBook({
          knowledgePoint: nextKnowledgePoint,
          status: nextStatus,
        });
        // 后端会按条件过滤；这里再按同一条件过滤一遍，
        // 这样在演示数据（mock）下筛选也能如实反映后端的筛选结果
        const filtered = loaded.filter((item) => {
          if (nextStatus && item.status !== nextStatus) return false;
          if (nextKnowledgePoint && item.knowledge_point !== nextKnowledgePoint) return false;
          return true;
        });
        setItems(filtered);
        if (collectOptions) {
          // 知识点筛选项只从全量列表里收集，避免筛选后选项自己消失
          const points = Array.from(
            new Set(loaded.map((item) => item.knowledge_point).filter(Boolean)),
          );
          setKnowledgeOptions(points);
        }
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "错题本加载失败，请稍后再试");
        setItems([]);
      } finally {
        setLoading(false);
      }
    },
    [],
  );

  useEffect(() => {
    void load("", "", true);
  }, [load]);

  const selectKnowledge = (next: string) => {
    setKnowledgePoint(next);
    void load(next, status);
  };

  const selectStatus = (next: string) => {
    setStatus(next);
    void load(knowledgePoint, next, !knowledgePoint && !next);
  };

  const clearFilters = () => {
    setKnowledgePoint("");
    setStatus("");
    void load("", "", true);
  };

  const handleRedo = async (itemId: string, answer: string) => {
    setRedoFailed("");
    try {
      const result = await redoError(itemId, answer);
      // 按请求的错题 ID 同步（而不是按返回体里的 ID），订正状态按判定结果算，
      // 与错题条目里显示的口径保持一致
      const nextStatus = redoStatus(result.redo.correct);
      setItems((prev) =>
        prev
          ? prev.map((item) =>
              item.id === itemId
                ? {
                    ...item,
                    status: nextStatus,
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

  const hasFilter = Boolean(knowledgePoint || status);

  return (
    <AppShell
      title="错题本"
      subtitle="把做错的题再做一遍，直到真的会了"
      icon={<NotebookPen className="h-5 w-5" />}
    >
      <div className="grid gap-5">
        <Card title="筛选" description="筛选条件会随请求一起发给后端">
          <div className="grid gap-4">
            <div>
              <p className="mb-2 text-sm text-muted">订正状态</p>
              <div className="flex flex-wrap gap-2">
                {STATUS_FILTERS.map((option) => (
                  <Chip
                    key={option.value}
                    active={status === option.value}
                    onClick={() => selectStatus(option.value)}
                  >
                    {option.label}
                  </Chip>
                ))}
              </div>
            </div>

            <div>
              <p className="mb-2 text-sm text-muted">知识点</p>
              <div className="flex flex-wrap gap-2">
                <Chip active={!knowledgePoint} onClick={() => selectKnowledge("")}>
                  全部知识点
                </Chip>
                {knowledgeOptions.map((point) => (
                  <Chip
                    key={point}
                    active={knowledgePoint === point}
                    onClick={() => selectKnowledge(point)}
                  >
                    {point}
                  </Chip>
                ))}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              {hasFilter ? (
                <Button
                  size="sm"
                  variant="ghost"
                  icon={<RotateCcw className="h-4 w-4" />}
                  onClick={clearFilters}
                >
                  清空条件
                </Button>
              ) : null}
              <span className="text-sm text-muted">筛选条件会随请求一起发给后端</span>
            </div>
          </div>
        </Card>

        {redoFailed ? (
          <ErrorState title="重做没提交上" message={redoFailed} />
        ) : null}

        <Card
          title="错题列表"
          extra={<Badge tone="primary">共 {items?.length ?? 0} 道</Badge>}
        >
          {error ? (
            <ErrorState
              title="错题本没加载出来"
              message={error}
              action={
                <Button
                  size="sm"
                  variant="soft"
                  onClick={() => void load(knowledgePoint, status)}
                >
                  重试
                </Button>
              }
            />
          ) : loading ? (
            <div className="grid gap-3">
              <CardSkeleton lines={3} />
              <CardSkeleton lines={3} />
            </div>
          ) : items && items.length ? (
            <ul className="grid gap-3">
              {items.map((item) => (
                <ErrorBookItem key={item.id} item={item} onRedo={handleRedo} />
              ))}
            </ul>
          ) : (
            <EmptyState
              icon={<NotebookPen className="h-5 w-5" />}
              title={hasFilter ? "这个条件下没有错题" : "错题本还是空的"}
              description={
                hasFilter
                  ? "换个知识点或状态再看看。"
                  : "错题本还没有错题：提交作业后，做错的题会自动收进来；重做一遍就算订正了。"
              }
            />
          )}
        </Card>

        <p className="text-sm text-muted">答对的题会自动标成「已订正」。</p>
      </div>
    </AppShell>
  );
}
