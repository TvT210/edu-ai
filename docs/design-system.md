# 设计系统 v2（2026-12-31 整站重做）

> 起因：旧界面沿用了医护系统的视觉语言（白底 + 蓝 + 等宽卡片），与"中学学习平台"的气质不符。
> 本轮**整站重做**：语义令牌 + 4 套配色 + 组件库 + 应用外壳 + 全局背景。
> 预览页：`/design`（所有组件 + 4 套配色的取样，改样式先看这一页）。

---

## 1. 4 套配色（2 深 2 浅，都不荧光）

配色不是拍脑袋来的，参考了三处公开口径：
- 暗色盘与**实测对比度**：[LaunchSrc 6 Dark Mode Colour Palettes](https://launchsrc.com/blog/dark-mode-colour-palettes)
  （背景 / 卡片 / 边框 / 正文 / 次要 / 强调六角色 + WCAG 实测值）
- 教育产品配色与"错题不要用刺眼红"：[Inspo AI EdTech Color Palette](https://www.inspoai.io/blogs/edtech-color-palette)
- 语义令牌的组织方式（`--background/--foreground/--primary/--muted/--border`）：
  [ColorVio: What colors does shadcn/ui use?](https://colorvio.com/guide/what-colors-does-shadcn-ui-use)
  （shadcn/ui 自己不出色板，用 Tailwind + Radix Colors 的 12 级色阶映射到语义角色）

| 主题 | 定位 | 背景 / 主色 / 强调 |
| --- | --- | --- |
| **晨雾青** `mist`（默认浅色） | 暖纸白底 + 深青墨字，白天长时间看不累 | `#F5F4EF` / `#0F766E` / `#BE4E3A` |
| **松林纸** `forest`（浅色） | 鼠尾草绿 + 沙金，安静、适合刷题 | `#F3F5F1` / `#3F7D5C` / `#C9A66B` |
| **星夜紫金** `night`（默认深色） | 深紫底 + 金色主色，沉浸感强 | `#131026` / `#E2B45C` / `#6B58C7` |
| **暖炭琥珀** `amber`（深色） | 暖炭底 + 琥珀主色，夜里看书不刺眼 | `#141210` / `#F0A35E` / `#A85038` |

切换方式：顶栏调色板按钮，或 `/design` 页的胶囊；选择存 `localStorage`，首屏用内联脚本先写
`data-theme` 防闪烁（见 `src/lib/theme.tsx`）。

**对比度是实测的，不是估计的**：`python tools/verify_theme_contrast.py` 逐对算 WCAG 对比度，
正文/次要文字 ≥ 4.5:1，弱化文字与状态色 ≥ 3:1，四套配色全部达标（退出码 0）。
本轮据此把浅色主题的弱化文字、警告色与珊瑚色加深过一轮——**看着好看但看不清的颜色不算过**。

---

## 2. 语义令牌（业务代码只认这些，不写死颜色）

颜色以 `R G B` 三元组存在 CSS 变量里，Tailwind 映射成 `rgb(var(--x) / <alpha-value>)`，
所以 `bg-primary/10`、`text-fg/70` 这类透明度修饰符都能用。

| 角色 | 类名 | 用途 |
| --- | --- | --- |
| 背景 | `bg-bg` | 页面底色 |
| 卡片 | `bg-surface` / `bg-surface-2` | 卡片、浮层、次级填充 |
| 描边 | `border-line` / `border-line-strong` | 分隔线、卡片边、悬停边 |
| 文字 | `text-fg` / `text-muted` / `text-subtle` | 正文 / 次要 / 弱化（提示、占位） |
| 主色 | `bg-primary` `text-primary-fg` `bg-primary-soft` `text-primary` | 主操作、选中态 |
| 强调 | `bg-accent` `text-accent-fg` `bg-accent-soft` `text-accent` | 重点卡、标签 |
| 状态 | `success` / `warning` / `danger` / `info`（各带 `-soft` 柔底） | 正确 / 注意 / 错误 / 提示 |
| 焦点 | `ring` | 键盘焦点环 |

配套：圆角 `rounded-sm/md/lg/xl/pill`；阴影 `shadow-soft/float/press`（深色主题靠边框表达层次）；
字号 `text-display` / `text-title` / `text-base`（正文不小于 16px）。

**禁用**：`bg-white`、`text-slate-*`、`border-rose-*`、`text-ink`、`bg-brand*`、`tone-*`、
`rounded-card`、`shadow-tile` 等旧类名。

---

## 3. 组件库（`src/components/ui/`）

`Button` / `IconButton`、`Card`（solid / glass / outline / ghost / highlight）、
`Badge` / `AiBadge` / `Chip`、`IconTile` / `StatCard`、`Progress` / `ProgressRing` / `Meter`、
`Skeleton` / `CardSkeleton` / `EmptyState`、`ErrorState`、`DataTable`、
`Field` / `TextInput` / `TextArea` / `Select` / `Slider` / `Switch` / `Checkbox` / `RadioGroup`、
`FilePicker`、`Tabs` / `Segmented`、`Modal` / `Drawer` / `Tooltip`、
`ToastProvider` / `useToast`、`Avatar` / `Kbd` / `Divider` / `Breadcrumb` / `Pagination` / `Accordion`、
`BottomNav` / `TaskItem`。

图标统一用 `lucide-react`，不再用 emoji 当图标。

---

## 4. 应用外壳与背景

- `AppShell`（`components/domain/shell/AppShell.tsx`）：左侧分组导航（学习 / 工具 / 教师）+
  顶栏（标题、身份、切换身份、配色切换）+ 移动端抽屉与底部导航；教师专属入口按身份显示。
- `AppBackground`：与配色呼应的低饱和光晕 + 细网格 + 暗角，光晕缓慢漂移（26s）。
- 动效工具类：`.enter`（配 `animationDelay` 错峰）、`.lift`、`.tap`、`.float-slow`、`.glass`、`.hairline`、`.skeleton`。
- **全部尊重 `prefers-reduced-motion`**：系统开了"减少动态效果"就不动。

---

## 5. 改样式的规矩

1. 先改 `globals.css` 的令牌或 `components/ui/*`，**不要**在业务页面里写一次性样式；
2. 改完看 `/design` 页，再看业务页；
3. 加颜色前先跑 `python tools/verify_theme_contrast.py`，别让新颜色破坏对比度；
4. 业务页面只准用语义令牌类，不准写死颜色。
