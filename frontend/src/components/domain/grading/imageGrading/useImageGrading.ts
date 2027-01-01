"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "@/lib/api";
import type { ImageGradingResultOut } from "@/lib/types";

import { fetchImageGradingTask, submitImageGrading } from "./imageGradingApi";

export type ImageGradingPhase = "idle" | "uploading" | "polling" | "done" | "failed";

/** 轮询间隔与上限：云端多模态模型首轮可能到 30s，90s 足够覆盖慢响应。 */
export const POLL_INTERVAL_MS = 1500;
export const POLL_TIMEOUT_MS = 90_000;

/**
 * 图片批改的页面级状态机：上传 → 轮询 → 出结果。
 *
 * 为什么要自己管轮询：后端是「POST 立刻返回 id，后台批改」，
 * 页面上要能一直给"正在做什么"的反馈，所以按固定节奏轮询直到 done/failed。
 */
export function useImageGrading() {
  const [phase, setPhase] = useState<ImageGradingPhase>("idle");
  const [progress, setProgress] = useState(0);
  const [stage, setStage] = useState(0);
  const [result, setResult] = useState<ImageGradingResultOut | null>(null);
  const [error, setError] = useState("");
  const [taskId, setTaskId] = useState("");

  const timerRef = useRef<number | null>(null);
  // 每次提交一个自增的 run 号：旧一轮的回调回来时直接忽略，避免串状态
  const runRef = useRef(0);

  useEffect(
    () => () => {
      runRef.current += 1;
      if (timerRef.current !== null) window.clearTimeout(timerRef.current);
    },
    [],
  );

  const reset = useCallback(() => {
    runRef.current += 1;
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    setPhase("idle");
    setProgress(0);
    setStage(0);
    setResult(null);
    setError("");
    setTaskId("");
  }, []);

  const submit = useCallback(async (file: File, subject: string, grade: string) => {
    const run = ++runRef.current;
    setPhase("uploading");
    setProgress(0);
    setStage(0);
    setResult(null);
    setError("");
    setTaskId("");

    // 上传进度拿不到真实字节数，用缓动逼近 90%，等服务器应答再补满
    const ramp = window.setInterval(() => {
      setProgress((current) => (current >= 88 ? current : current + 6));
    }, 300);

    let created: { id: string };
    try {
      created = await submitImageGrading(file, subject, grade);
    } catch (err) {
      setPhase("failed");
      setError(
        err instanceof ApiError ? err.message : "图片没能上传成功，请检查网络后再试一次",
      );
      return;
    } finally {
      window.clearInterval(ramp);
    }

    if (run !== runRef.current) return;
    setProgress(100);
    setTaskId(created.id);
    setPhase("polling");

    const startedAt = Date.now();

    const poll = async () => {
      if (run !== runRef.current) return;
      const elapsed = Date.now() - startedAt;
      setStage(elapsed < 6000 ? 0 : elapsed < 15000 ? 1 : 2);

      try {
        const current = await fetchImageGradingTask(created.id);
        if (run !== runRef.current) return;

        if (current.status === "done") {
          if (!current.result) {
            setPhase("failed");
            setError("批改结果里没有题目明细，请重新上传一张图片");
            return;
          }
          setResult(current.result);
          setPhase("done");
          return;
        }

        if (current.status === "failed") {
          setPhase("failed");
          setError(
            "图片批改失败：没有从图片里识别出完整题目，请换一张更清晰、光线更足的图片再试一次。",
          );
          return;
        }

        if (elapsed > POLL_TIMEOUT_MS) {
          setPhase("failed");
          setError("等太久还没批改完，请稍后再试，或换一张小一点的图片。");
          return;
        }

        timerRef.current = window.setTimeout(() => {
          void poll();
        }, POLL_INTERVAL_MS);
      } catch (err) {
        setPhase("failed");
        setError(
          err instanceof ApiError ? err.message : "批改进度没能取回来，请稍后再试一次",
        );
      }
    };

    await poll();
  }, []);

  return { phase, progress, stage, result, error, taskId, submit, reset };
}
