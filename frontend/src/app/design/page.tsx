"use client";

import { useState } from "react";

import { Sparkles, Star, TrendingUp } from "lucide-react";

import { AppShell } from "@/components/domain/shell/AppShell";
import { ThemeSwitcher } from "@/components/domain/shell/ThemeSwitcher";
import {
  Accordion,
  AiBadge,
  Avatar,
  Badge,
  Breadcrumb,
  Button,
  Card,
  Checkbox,
  Chip,
  DataTable,
  Divider,
  Drawer,
  EmptyState,
  ErrorState,
  Field,
  IconButton,
  IconTile,
  Kbd,
  Meter,
  Modal,
  Pagination,
  Progress,
  ProgressRing,
  RadioGroup,
  Segmented,
  Select,
  Skeleton,
  Slider,
  StatCard,
  Switch,
  Tabs,
  TextArea,
  TextInput,
  Tooltip,
  useToast,
} from "@/components/ui";
import { THEMES, useTheme } from "@/lib/theme";

/**
 * 设计系统预览页：所有组件 + 4 套配色的取样。
 * 改设计系统时先看这一页，别在业务页面里试。
 */
export default function DesignPage() {
  const { theme, setTheme } = useTheme();
  const { push } = useToast();
  const [tab, setTab] = useState("overview");
  const [segment, setSegment] = useState<"day" | "week" | "month">("week");
  const [slider, setSlider] = useState(40);
  const [switchOn, setSwitchOn] = useState(true);
  const [checked, setChecked] = useState(true);
  const [level, setLevel] = useState<"basic" | "zhongkao" | "gaokao">("basic");
  const [page, setPage] = useState(2);
  const [modalOpen, setModalOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);

  return (
    <AppShell
      title="设计系统预览"
      subtitle="组件库 + 4 套配色（2 深 2 浅），改样式先看这一页"
      icon={<Sparkles className="h-5 w-5" />}
      breadcrumbs={<Breadcrumb items={[{ label: "学习台", href: "/" }, { label: "设计系统" }]} />}
      actions={
        <div className="flex flex-wrap items-center gap-2">
          <ThemeSwitcher />
          {THEMES.map((item) => (
            <Chip
              key={item.id}
              active={item.id === theme}
              onClick={() => setTheme(item.id)}
              icon={
                <span
                  style={{ backgroundColor: item.swatch[1] }}
                  className="h-3 w-3 rounded-full border border-line"
                />
              }
            >
              {item.name}
            </Chip>
          ))}
        </div>
      }
    >
      <div className="grid gap-5">
        <Card title="按钮" description="主操作、次要、幽灵、描边、危险、加载态">
          <div className="flex flex-wrap items-center gap-3">
            <Button>主要操作</Button>
            <Button variant="secondary">次要</Button>
            <Button variant="soft">柔和</Button>
            <Button variant="ghost">幽灵</Button>
            <Button variant="outline">描边</Button>
            <Button variant="danger">危险</Button>
            <Button loading>加载中</Button>
            <Button size="sm" icon={<Star className="h-4 w-4" />}>
              带图标
            </Button>
            <IconButton aria-label="收藏">
              <Star className="h-4 w-4" />
            </IconButton>
          </div>
        </Card>

        <Card title="标签与胶囊" description="语义色调，不靠纯色块区分状态">
          <div className="flex flex-wrap items-center gap-2">
            <Badge>中性</Badge>
            <Badge tone="primary">主色</Badge>
            <Badge tone="accent">强调</Badge>
            <Badge tone="success">正确</Badge>
            <Badge tone="warning">注意</Badge>
            <Badge tone="danger">错误</Badge>
            <Badge tone="info">提示</Badge>
            <AiBadge />
            <Chip active>已选中</Chip>
            <Chip>未选中</Chip>
          </div>
        </Card>

        <Card title="页签与分段" description="切换由外部受控，方便和请求联动">
          <div className="flex flex-col gap-4">
            <Tabs
              value={tab}
              onChange={setTab}
              items={[
                { key: "overview", label: "总览" },
                { key: "detail", label: "明细", badge: <Badge size="sm">3</Badge> },
                { key: "history", label: "历史" },
              ]}
            />
            <Tabs
              variant="underline"
              value={tab}
              onChange={setTab}
              items={[
                { key: "overview", label: "总览" },
                { key: "detail", label: "明细" },
                { key: "history", label: "历史" },
              ]}
            />
            <Segmented
              value={segment}
              onChange={setSegment}
              options={[
                { value: "day", label: "按天" },
                { value: "week", label: "按周" },
                { value: "month", label: "按月" },
              ]}
            />
          </div>
        </Card>

        <Card title="表单" description="字段、输入、选择、滑块、开关、单选">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="标题" required hint="最多 40 字">
              <TextInput placeholder="例如：二次函数顶点练习" />
            </Field>
            <Field label="学科">
              <Select defaultValue="math">
                <option value="math">数学</option>
                <option value="english">英语</option>
                <option value="physics">物理</option>
              </Select>
            </Field>
            <Field label="作答" hint="支持多行">
              <TextArea placeholder="写下你的解题过程" />
            </Field>
            <div className="flex flex-col justify-between gap-4">
              <Slider label="参数 a" value={slider} min={0} max={100} onChange={setSlider} />
              <Switch
                checked={switchOn}
                onChange={setSwitchOn}
                label="自动朗读题目"
                description="进入题目后自动播报题干"
              />
              <Checkbox checked={checked} onChange={setChecked} label="提交前先自查一遍" />
            </div>
          </div>
          <div className="mt-4">
            <RadioGroup
              name="level"
              value={level}
              onChange={setLevel}
              options={[
                { value: "basic", label: "入门", hint: "短句、宽松纠错" },
                { value: "zhongkao", label: "中考", hint: "中等句长、适中纠错" },
                { value: "gaokao", label: "高考", hint: "长句、严格纠错" },
              ]}
            />
          </div>
        </Card>

        <div className="grid gap-5 lg:grid-cols-2">
          <Card title="数据展示" description="统计卡、进度、环形、分段条">
            <div className="grid gap-3 sm:grid-cols-2">
              <StatCard label="学习时长" value={46} unit="分钟" delta={12} />
              <StatCard
                label="综合掌握"
                value={62}
                unit="%"
                delta={-4}
                tone="accent"
                icon={<TrendingUp className="h-4 w-4" />}
              />
            </div>
            <div className="mt-4 flex items-center gap-6">
              <ProgressRing value={68} label="今日目标" />
              <div className="flex-1">
                <Progress value={68} label="完成进度" />
                <Meter
                  className="mt-4"
                  segments={[
                    { label: "公式记错", value: 46, tone: "danger" },
                    { label: "计算失误", value: 38, tone: "warning" },
                    { label: "审题不清", value: 27, tone: "info" },
                    { label: "思路偏差", value: 17, tone: "primary" },
                  ]}
                />
              </div>
            </div>
          </Card>

          <Card title="入口与骨架" description="入口卡、空态、错误态、加载态">
            <div className="grid gap-3 sm:grid-cols-2">
              <IconTile
                icon={<Star className="h-5 w-5" />}
                title="错题本"
                subtitle="归集 · 重做"
                badge={<Badge size="sm" tone="warning">2</Badge>}
              />
              <IconTile icon={<Sparkles className="h-5 w-5" />} title="虚拟外教" subtitle="口语陪练" tone="accent" />
            </div>
            <div className="mt-4 grid gap-3">
              <EmptyState title="还没有错题" description="提交作业后，错题会自动收进来" />
              <ErrorState
                title="没能取到数据"
                message="网络抖动或服务未启动，点重试再试一次"
                action={<Button size="sm" variant="secondary">重试</Button>}
              />
              <div className="flex items-center gap-3 rounded-md border border-line bg-surface p-4">
                <Skeleton className="h-10 w-10 rounded-full" />
                <div className="flex-1 space-y-2">
                  <Skeleton className="h-3 w-1/2" />
                  <Skeleton className="h-3 w-3/4" />
                </div>
              </div>
            </div>
          </Card>
        </div>

        <Card title="表格" description="列定义 + 行渲染；空数据有专门说法">
          <DataTable
            columns={[
              { key: "point", title: "知识点" },
              { key: "mastery", title: "掌握度", align: "right", render: (row) => `${row.mastery}%` },
              { key: "trend", title: "趋势", render: (row) => <Badge size="sm" tone={row.trend === "up" ? "success" : "danger"}>{row.trend === "up" ? "上升" : "下降"}</Badge> },
            ]}
            rows={[
              { point: "二次函数的图像与性质", mastery: 42, trend: "down" },
              { point: "一次函数与反比例函数", mastery: 78, trend: "up" },
            ]}
            caption="示例数据"
          />
          <div className="mt-4">
            <Pagination page={page} pageCount={4} onChange={setPage} />
          </div>
        </Card>

        <Card title="浮层与反馈" description="对话框、抽屉、提示、轻提示">
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="secondary" onClick={() => setModalOpen(true)}>
              打开对话框
            </Button>
            <Button variant="ghost" onClick={() => setDrawerOpen(true)}>
              打开抽屉
            </Button>
            <Tooltip content="提示内容：悬停或聚焦时出现">
              <Button variant="outline">悬停看提示</Button>
            </Tooltip>
            <Button
              variant="soft"
              onClick={() =>
                push({ title: "已保存", description: "你的作答已提交", tone: "success" })
              }
            >
              触发轻提示
            </Button>
            <Kbd>Ctrl</Kbd>
            <Kbd>K</Kbd>
          </div>
          <Divider label="分割线" />
          <Accordion title="手风琴：折叠内容" extra={<Badge size="sm">可展开</Badge>}>
            这里是折叠区内容，用原生 details 实现，键盘可达。
          </Accordion>
          <div className="mt-3 flex items-center gap-3">
            <Avatar name="同学" />
            <Avatar name="老师" tone="accent" size="lg" />
            <Avatar name="王" tone="info" size="sm" />
          </div>
        </Card>
      </div>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="确认提交"
        description="提交后不能再修改作答"
        footer={
          <>
            <Button variant="ghost" onClick={() => setModalOpen(false)}>
              再检查一下
            </Button>
            <Button onClick={() => setModalOpen(false)}>确认提交</Button>
          </>
        }
      >
        <p className="text-base text-muted">
          提交后会立刻生成批改任务，主观题给参考分并等待教师复核。
        </p>
      </Modal>

      <Drawer open={drawerOpen} onClose={() => setDrawerOpen(false)} title="详情">
        <p className="text-base text-muted">抽屉内容区，可放详情、筛选或导航。</p>
      </Drawer>
    </AppShell>
  );
}
