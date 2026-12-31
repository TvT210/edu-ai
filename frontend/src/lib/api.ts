/**
 * 后端调用统一入口：页面与组件不得直接 fetch。
 * 响应约定见 docs/api-contract.md：{ code, message, data, request_id }，code !== 0 视为失败。
 */

import { mockGet, mockPost } from "@/lib/mock";
import { readSession } from "@/lib/session";

export const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://127.0.0.1:8000";

/** mock 开关：为 1 时所有请求走本地假数据（后端未就绪时前端照常开发）。 */
export const USE_MOCK = process.env.NEXT_PUBLIC_USE_MOCK === "1";

export class ApiError extends Error {
  constructor(
    readonly code: number,
    message: string,
  ) {
    super(message);
  }
}

type Envelope<T> = {
  code: number;
  message: string;
  data: T;
  request_id: string;
};

/** 当前身份请求头（认证域落地后换成 token，调用方不用改）。 */
function identityHeaders(): Record<string, string> {
  const session = readSession();
  return { "X-Student-Id": session.userId, "X-Role": session.role };
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  if (USE_MOCK) {
    const method = (init?.method ?? "GET").toUpperCase();
    const isFormData = typeof FormData !== "undefined" && init?.body instanceof FormData;
    const payload =
      init?.body && !isFormData ? (JSON.parse(String(init.body)) as unknown) : undefined;
    const hit = method === "POST" ? mockPost(path, payload) : mockGet(path);
    if (!hit.found) {
      throw new ApiError(10002, `mock 未覆盖该接口：${method} ${path}`);
    }
    return hit.data as T;
  }

  const isFormData = typeof FormData !== "undefined" && init?.body instanceof FormData;
  const resp = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(isFormData ? {} : { "Content-Type": "application/json" }),
      ...identityHeaders(),
      ...(init?.headers ?? {}),
    },
  });

  // 先读业务体再判成败：后端把业务错误码放在 body 里（如 60001 样本不足），
  // 只看 HTTP 状态会把"样本不足"误报成"请求失败"。
  let body: Envelope<T> | null = null;
  try {
    body = (await resp.json()) as Envelope<T>;
  } catch {
    body = null;
  }

  if (body && typeof body.code === "number") {
    if (body.code !== 0) {
      throw new ApiError(body.code, body.message);
    }
    return body.data;
  }
  if (!resp.ok) {
    throw new ApiError(resp.status, `请求失败：${resp.status}`);
  }
  throw new ApiError(10009, "服务返回了无法识别的响应");
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, payload?: unknown) =>
    request<T>(path, {
      method: "POST",
      body: payload === undefined ? undefined : JSON.stringify(payload),
    }),
  /** 文件上传（multipart：不手动设 Content-Type，交给浏览器带 boundary）。 */
  upload: <T>(path: string, form: FormData) =>
    request<T>(path, { method: "POST", body: form }),
};
