"use client";

import { useEffect, useState } from "react";

import { Loader2, Wifi, WifiOff } from "lucide-react";

import { Badge } from "@/components/ui";
import { api } from "@/lib/api";
import type { HealthOut } from "@/lib/types";

type HealthTone = "neutral" | "success" | "danger";

/** 后端健康状态徽标：用于首页快速确认前后端是否连通。 */
export function HealthBadge() {
  const [state, setState] = useState<{ text: string; tone: HealthTone; loading: boolean }>({
    text: "检测中…",
    tone: "neutral",
    loading: true,
  });

  useEffect(() => {
    let alive = true;
    api
      .get<HealthOut>("/api/v1/meta/health")
      .then((data) => {
        if (!alive) return;
        const providers = data.providers.length ? data.providers.join("、") : "未配置";
        setState({ text: `后端在线 · Provider：${providers}`, tone: "success", loading: false });
      })
      .catch(() => {
        if (!alive) return;
        setState({ text: "后端未连接（检查 8000 端口）", tone: "danger", loading: false });
      });
    return () => {
      alive = false;
    };
  }, []);

  const icon = state.loading ? (
    <Loader2 aria-hidden className="h-3.5 w-3.5 animate-spin" />
  ) : state.tone === "success" ? (
    <Wifi aria-hidden className="h-3.5 w-3.5" />
  ) : (
    <WifiOff aria-hidden className="h-3.5 w-3.5" />
  );

  return (
    <Badge tone={state.tone} icon={icon}>
      {state.text}
    </Badge>
  );
}
