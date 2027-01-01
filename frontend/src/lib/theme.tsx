"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

/**
 * 主题：4 套配色（2 深 2 浅），语义令牌见 src/app/globals.css。
 * 切换只改 <html data-theme>，组件不改一行代码；选择存 localStorage。
 */

export type ThemeId = "mist" | "forest" | "night" | "amber";

export type ThemeMeta = {
  id: ThemeId;
  name: string;
  desc: string;
  dark: boolean;
  /** 切换器上的三个取样色：背景 / 主色 / 强调色 */
  swatch: [string, string, string];
};

export const THEMES: ThemeMeta[] = [
  {
    id: "mist",
    name: "晨雾青",
    desc: "暖纸白底 + 深青墨字，白天长时间看不累",
    dark: false,
    swatch: ["#F5F4EF", "#0F766E", "#D9695A"],
  },
  {
    id: "forest",
    name: "松林纸",
    desc: "鼠尾草绿 + 沙金，安静、适合刷题",
    dark: false,
    swatch: ["#F3F5F1", "#3F7D5C", "#C9A66B"],
  },
  {
    id: "night",
    name: "星夜紫金",
    desc: "深紫底 + 金色主色，沉浸感强",
    dark: true,
    swatch: ["#131026", "#E2B45C", "#8E7BD8"],
  },
  {
    id: "amber",
    name: "暖炭琥珀",
    desc: "暖炭底 + 琥珀主色，夜里看书不刺眼",
    dark: true,
    swatch: ["#141210", "#F0A35E", "#C06A52"],
  },
];

const STORAGE_KEY = "edu-ai.theme";
const DEFAULT_THEME: ThemeId = "night";

type ThemeContextValue = {
  theme: ThemeId;
  setTheme: (id: ThemeId) => void;
  themes: ThemeMeta[];
};

const ThemeContext = createContext<ThemeContextValue>({
  theme: DEFAULT_THEME,
  setTheme: () => {},
  themes: THEMES,
});

function applyTheme(id: ThemeId) {
  if (typeof document === "undefined") return;
  document.documentElement.dataset.theme = id;
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setThemeState] = useState<ThemeId>(DEFAULT_THEME);

  useEffect(() => {
    const stored = window.localStorage.getItem(STORAGE_KEY) as ThemeId | null;
    const initial = stored && THEMES.some((t) => t.id === stored) ? stored : DEFAULT_THEME;
    setThemeState(initial);
    applyTheme(initial);
  }, []);

  const setTheme = useCallback((id: ThemeId) => {
    setThemeState(id);
    applyTheme(id);
    window.localStorage.setItem(STORAGE_KEY, id);
  }, []);

  const value = useMemo(() => ({ theme, setTheme, themes: THEMES }), [theme, setTheme]);

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): ThemeContextValue {
  return useContext(ThemeContext);
}

/**
 * 首屏防闪烁脚本：在 React 接管前先把 data-theme 写上。
 * 内联进 layout.tsx 的 <head>。
 */
export const themeInitScript = `
(function () {
  try {
    var key = "${STORAGE_KEY}";
    var stored = window.localStorage.getItem(key);
    var ok = ${JSON.stringify(THEMES.map((t) => t.id))};
    var id = ok.indexOf(stored) > -1 ? stored : "${DEFAULT_THEME}";
    document.documentElement.dataset.theme = id;
  } catch (e) {
    document.documentElement.dataset.theme = "${DEFAULT_THEME}";
  }
})();
`;
