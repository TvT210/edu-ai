"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import type { HealthOut } from "@/lib/types";

/** 后端健康状态徽标：用于首页快速确认前后端是否连通。 */
export function HealthBadge() {
  const [state, setState] = useState<{ text: string; tone: "ok" | "warn" | "err" }>({
    text: "检测中…",
    tone: "warn",
  });

  useEffect(() => {
    let alive = true;
    api
      .get<HealthOut>("/api/v1/meta/health")
      .then((data) => {
        if (!alive) return;
        const providers = data.providers.length ? data.providers.join("、") : "未配置";
        setState({ text: `后端在线 · Provider：${providers}`, tone: "ok" });
      })
      .catch(() => {
        if (!alive) return;
        setState({ text: "后端未连接（检查 8000 端口）", tone: "err" });
      });
    return () => {
      alive = false;
    };
  }, []);

  const toneClass =
    state.tone === "ok"
      ? "bg-emerald-50 text-emerald-700 border-emerald-200"
      : state.tone === "err"
        ? "bg-rose-50 text-rose-700 border-rose-200"
        : "bg-amber-50 text-amber-700 border-amber-200";

  return (
    <span className={`inline-flex items-center rounded-full border px-3 py-1 text-sm ${toneClass}`}>
      {state.text}
    </span>
  );
}
