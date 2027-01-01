"use client";

import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

import { CheckCircle2, Info, TriangleAlert, X } from "lucide-react";

import { IconButton } from "./Button";

/**
 * 轻提示（Toast）：操作反馈用，不打断用户。
 * 用法：`const { push } = useToast(); push({ title: "已保存", tone: "success" })`
 */

type Tone = "info" | "success" | "warning" | "danger";

type ToastItem = {
  id: number;
  title: string;
  description?: string;
  tone: Tone;
};

type ToastContextValue = {
  push: (toast: Omit<ToastItem, "id">) => void;
};

const ToastContext = createContext<ToastContextValue>({ push: () => {} });

const TONE_ICON: Record<Tone, ReactNode> = {
  info: <Info aria-hidden className="h-4 w-4 text-info" />,
  success: <CheckCircle2 aria-hidden className="h-4 w-4 text-success" />,
  warning: <TriangleAlert aria-hidden className="h-4 w-4 text-warning" />,
  danger: <TriangleAlert aria-hidden className="h-4 w-4 text-danger" />,
};

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);

  const push = useCallback((toast: Omit<ToastItem, "id">) => {
    const id = Date.now() + Math.random();
    setItems((prev) => [...prev, { ...toast, id }]);
    window.setTimeout(() => {
      setItems((prev) => prev.filter((item) => item.id !== id));
    }, 4200);
  }, []);

  const dismiss = useCallback((id: number) => {
    setItems((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const value = useMemo(() => ({ push }), [push]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed inset-x-0 bottom-4 z-50 mx-auto flex max-w-md flex-col gap-2 px-4"
      >
        {items.map((item) => (
          <div
            key={item.id}
            className="enter pointer-events-auto flex items-start gap-3 rounded-md border border-line bg-surface px-4 py-3 shadow-float"
          >
            <span className="mt-0.5">{TONE_ICON[item.tone]}</span>
            <div className="min-w-0 flex-1">
              <p className="text-base font-medium text-fg">{item.title}</p>
              {item.description ? (
                <p className="mt-0.5 text-sm text-muted">{item.description}</p>
              ) : null}
            </div>
            <IconButton size="sm" onClick={() => dismiss(item.id)} aria-label="关闭提示">
              <X className="h-3.5 w-3.5" />
            </IconButton>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  return useContext(ToastContext);
}
