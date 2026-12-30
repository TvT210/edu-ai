/**
 * 后端调用统一入口：页面与组件不得直接 fetch。
 * 响应约定见 docs/api-contract.md：{ code, message, data, request_id }，code !== 0 视为失败。
 */

import { mockGet, mockPost } from "@/lib/mock";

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

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  if (USE_MOCK) {
    const method = (init?.method ?? "GET").toUpperCase();
    const payload = init?.body ? (JSON.parse(String(init.body)) as unknown) : undefined;
    const hit = method === "POST" ? mockPost(path, payload) : mockGet(path);
    if (!hit.found) {
      throw new ApiError(10002, `mock 未覆盖该接口：${method} ${path}`);
    }
    return hit.data as T;
  }

  const resp = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!resp.ok) {
    throw new ApiError(resp.status, `请求失败：${resp.status}`);
  }
  const body = (await resp.json()) as Envelope<T>;
  if (body.code !== 0) {
    throw new ApiError(body.code, body.message);
  }
  return body.data;
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, payload?: unknown) =>
    request<T>(path, {
      method: "POST",
      body: payload === undefined ? undefined : JSON.stringify(payload),
    }),
};
