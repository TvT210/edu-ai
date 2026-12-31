/**
 * 会话（登录与角色切换）。
 *
 * 说明：后端认证域（契约 §1）还没落地，当前身份用请求头 `X-Student-Id` / `X-Role`
 * 传递（见 `backend/app/core/auth.py`）。这里保存"当前是谁"，并让 api 层自动带上。
 * 接入正式登录后，只需要把 `readSession()` 换成 token 解析，调用方不用改。
 */

"use client";

import { useCallback, useEffect, useState } from "react";

export type Role = "student" | "teacher";

export type Session = {
  userId: string;
  name: string;
  role: Role;
};

const STORAGE_KEY = "edu-ai.session";

export const DEFAULT_STUDENT: Session = {
  userId: "student-01",
  name: "同学",
  role: "student",
};

export const TEACHER: Session = {
  userId: "teacher-01",
  name: "老师",
  role: "teacher",
};

export function readSession(): Session {
  if (typeof window === "undefined") return DEFAULT_STUDENT;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return DEFAULT_STUDENT;
    const parsed = JSON.parse(raw) as Partial<Session>;
    const role: Role = parsed.role === "teacher" ? "teacher" : "student";
    return {
      userId: parsed.userId || DEFAULT_STUDENT.userId,
      name: parsed.name || (role === "teacher" ? "老师" : "同学"),
      role,
    };
  } catch {
    return DEFAULT_STUDENT;
  }
}

export function writeSession(session: Session): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
}

export function useSession() {
  const [session, setSession] = useState<Session>(DEFAULT_STUDENT);

  useEffect(() => {
    setSession(readSession());
  }, []);

  const signIn = useCallback((next: Session) => {
    writeSession(next);
    setSession(next);
  }, []);

  const signOut = useCallback(() => {
    signIn(DEFAULT_STUDENT);
  }, [signIn]);

  const switchRole = useCallback(() => {
    setSession((prev) => {
      const next: Session =
        prev.role === "teacher"
          ? { ...DEFAULT_STUDENT, userId: "student-01", name: "同学" }
          : { ...TEACHER };
      writeSession(next);
      return next;
    });
  }, []);

  return { session, signIn, signOut, switchRole };
}
