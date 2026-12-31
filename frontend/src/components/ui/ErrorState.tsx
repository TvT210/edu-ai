import type { ReactNode } from "react";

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
      className="enter rounded-card border border-rose-200 bg-rose-50 px-5 py-4"
    >
      <p className="text-base font-semibold text-rose-700">{title}</p>
      <p className="mt-1 text-base text-rose-600">{message}</p>
      {action ? <div className="mt-3">{action}</div> : null}
    </div>
  );
}
