/**
 * 兼容层：旧页面从 `@/components/domain/shell/PageShell` 引入的外壳。
 * 新代码统一用 `AppShell`（侧栏 + 顶栏 + 移动端抽屉/底部导航）。
 */
export { AppShell, AppShell as PageShell } from "./AppShell";
