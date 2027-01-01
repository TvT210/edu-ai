import type { ReactNode } from "react";

import { AlertTriangle } from "lucide-react";

/**
 * 错误态：把"出了什么事"和"能做什么"分开说，别只丢一句红色文字。
 */
export function ErrorState({
  title = "没能完成",
  message,
  action,
}: {
  title?: string;
  message: string;
  action?: ReactNode;
}) {
  return (
    <div
      role="alert"
      className="enter rounded-lg border border-danger/25 bg-danger-soft px-5 py-4"
    >
      <div className="flex items-start gap-3">
        <AlertTriangle aria-hidden className="mt-0.5 h-5 w-5 shrink-0 text-danger" />
        <div className="min-w-0">
          <p className="text-base font-semibold text-danger">{title}</p>
          <p className="mt-1 text-base text-fg/80">{message}</p>
          {action ? <div className="mt-3">{action}</div> : null}
        </div>
      </div>
    </div>
  );
}
