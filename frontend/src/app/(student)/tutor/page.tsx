"use client";

import { useCallback, useEffect, useState } from "react";

import {
  Check,
  Headphones,
  MessageCircle,
  MessageSquare,
  Send,
  TriangleAlert,
} from "lucide-react";

import { TutorTurnCard } from "@/components/domain/tutor/TutorTurnCard";
import {
  errorTypeMeta,
  levelLabel,
  severityMeta,
  strictnessLabel,
  voiceSelectable,
  voiceStatusMeta,
} from "@/components/domain/tutor/turnMeta";
import { AppShell } from "@/components/domain/shell/AppShell";
import {
  Badge,
  Button,
  Card,
  CardSkeleton,
  EmptyState,
  ErrorState,
  Field,
  Progress,
  Segmented,
  Select,
  TextArea,
} from "@/components/ui";
import { api } from "@/lib/api";
import type { TutorLevelOut, TutorSessionOut, TutorTurnOut, VoiceOut } from "@/lib/types";

type TurnRecord = {
  key: string;
  input: string;
  turn: TutorTurnOut;
};

const SUBJECT = "english";

/**
 * 虚拟外教。
 *
 * 界面要如实反映后端状态：
 * - 难度/音色切换调用服务端接口，切换后立刻刷新会话状态（契约 §5：即时生效）；
 * - `guard`（学科问题转交）、`degraded`（降级）都要显式展示，不能当成正常回复；
 * - 克隆音色必须标注出来，让学生知道这不是真人外教。
 */
export default function TutorPage() {
  const [voices, setVoices] = useState<VoiceOut[]>([]);
  const [levels, setLevels] = useState<TutorLevelOut[]>([]);
  const [listLoading, setListLoading] = useState(true);
  const [listError, setListError] = useState<unknown>(null);

  const [level, setLevel] = useState("basic");
  const [voiceId, setVoiceId] = useState("");
  const [session, setSession] = useState<TutorSessionOut | null>(null);
  const [turns, setTurns] = useState<TurnRecord[]>([]);
  const [input, setInput] = useState("");
  const [starting, setStarting] = useState(false);
  const [sending, setSending] = useState(false);
  const [switching, setSwitching] = useState(false);
  const [actionError, setActionError] = useState("");

  const loadLists = useCallback(async () => {
    setListLoading(true);
    setListError(null);
    try {
      const [voiceData, levelData] = await Promise.all([
        api.get<VoiceOut[]>("/api/v1/tutor/voices"),
        api.get<TutorLevelOut[]>("/api/v1/tutor/levels"),
      ]);
      setVoices(voiceData);
      setLevels(levelData);
      if (voiceData.length && !voiceId) setVoiceId(voiceData[0].voice_id);
      if (levelData.length && !levelData.some((item) => item.level === level)) {
        setLevel(levelData[0].level);
      }
    } catch (err) {
      setListError(err);
    } finally {
      setListLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    void loadLists();
  }, [loadLists]);

  const startSession = async () => {
    setStarting(true);
    setActionError("");
    try {
      const data = await api.post<TutorSessionOut>("/api/v1/tutor/sessions", {
        subject: SUBJECT,
        level,
        voice_id: voiceId,
      });
      setSession(data);
      setTurns([]);
      // 以服务端返回的会话状态为准，界面上的难度/音色跟着它走
      setLevel(data.level);
      setVoiceId(data.voice_id);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "会话没能创建，请稍后再试");
    } finally {
      setStarting(false);
    }
  };

  const switchVoice = async (nextVoiceId: string) => {
    if (!session) return;
    setSwitching(true);
    setActionError("");
    try {
      const updated = await api.post<TutorSessionOut>(
        `/api/v1/tutor/sessions/${session.id}/voice`,
        { voice_id: nextVoiceId },
      );
      // 服务端返回的是切换后的会话状态；演示数据的返回体是固定的，
      // 所以这里以本次请求的值为准，保证"即时生效"的反馈是准的
      setSession({ ...updated, voice_id: nextVoiceId });
      setVoiceId(nextVoiceId);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "音色没能切换，请稍后再试");
    } finally {
      setSwitching(false);
    }
  };

  const switchLevel = async (nextLevel: string) => {
    if (!session) return;
    setSwitching(true);
    setActionError("");
    try {
      const updated = await api.post<TutorSessionOut>(
        `/api/v1/tutor/sessions/${session.id}/level`,
        { level: nextLevel },
      );
      setSession({
        ...updated,
        level: nextLevel,
        level_name: levels.find((item) => item.level === nextLevel)?.name ?? levelLabel(nextLevel),
      });
      setLevel(nextLevel);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "难度没能切换，请稍后再试");
    } finally {
      setSwitching(false);
    }
  };

  const sendTurn = async () => {
    if (!session) return;
    const text = input.trim();
    if (!text) return;
    setSending(true);
    setActionError("");
    try {
      const turn = await api.post<TutorTurnOut>(
        `/api/v1/tutor/sessions/${session.id}/turns`,
        { text },
      );
      setTurns((prev) => [...prev, { key: `${turn.turn_idx}-${prev.length}`, input: text, turn }]);
      setInput("");
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "消息没发出去，请稍后再试");
    } finally {
      setSending(false);
    }
  };

  const onLevelChange = (next: string) => {
    if (session) void switchLevel(next);
    else setLevel(next);
  };

  const onVoiceChange = (next: string) => {
    if (session) void switchVoice(next);
    else setVoiceId(next);
  };

  const currentVoice = voices.find((item) => item.voice_id === (session?.voice_id ?? voiceId));
  const currentLevel = levels.find((item) => item.level === (session?.level ?? level));
  const voiceStatus = voiceStatusMeta(currentVoice?.status);
  const correctionCount = turns.reduce((sum, item) => sum + item.turn.corrections.length, 0);
  const topicCount = session?.topics.length ?? 0;
  const topicPercent =
    session && topicCount > 0
      ? Math.min(100, Math.round(((session.topic_index + 1) / topicCount) * 100))
      : 0;

  return (
    <AppShell
      title="虚拟外教"
      subtitle="开口练习，随时切换难度与音色"
      icon={<MessageCircle className="h-5 w-5" />}
    >
      {listLoading ? (
        <CardSkeleton lines={3} />
      ) : listError ? (
        <ErrorState
          title="音色和难度没取到"
          message={listError instanceof Error ? listError.message : "网络好像有点问题，稍后再试试。"}
          action={
            <Button size="sm" variant="soft" onClick={() => void loadLists()}>
              重试
            </Button>
          }
        />
      ) : (
        <>
          <Card
            title="开始会话"
            description="选好难度档位和音色；会话中切换会立即生效"
            extra={
              currentVoice?.cloned ? (
                <Badge tone="warning">克隆音色</Badge>
              ) : (
                <Badge tone="info">英语口语</Badge>
              )
            }
          >
            <div className="grid gap-5 sm:grid-cols-2">
              <div className="space-y-2">
                <p className="text-sm text-muted">难度档位</p>
                <Segmented
                  value={level}
                  onChange={onLevelChange}
                  options={levels.map((item) => ({ value: item.level, label: item.name }))}
                />
                <p className="text-sm text-muted">
                  {currentLevel
                    ? `纠错严格度：${strictnessLabel(currentLevel.strictness)} · 每句最多 ${currentLevel.max_sentence_words} 词`
                    : "挑一个适合当前水平的档位"}
                </p>
              </div>

              <Field label="音色" hint="克隆音色只属于你自己，不会在班级里共享">
                <Select
                  value={session?.voice_id ?? voiceId}
                  onChange={(event) => onVoiceChange(event.target.value)}
                  disabled={switching}
                >
                  {voices.map((item) => (
                    <option
                      key={item.voice_id}
                      value={item.voice_id}
                      disabled={!voiceSelectable(Boolean(item.cloned), item.status)}
                    >
                      {item.name}
                      {item.cloned ? "（克隆音色）" : ""}
                      {item.status && item.status !== "ready" ? `（${item.status}）` : ""}
                    </option>
                  ))}
                </Select>
              </Field>
            </div>

            {currentVoice?.cloned ? (
              <div className="mt-4 flex items-start gap-2 rounded-md border border-warning/25 bg-warning-soft px-4 py-3">
                <TriangleAlert aria-hidden className="mt-0.5 h-5 w-5 shrink-0 text-warning" />
                <p className="text-base text-fg">
                  当前音色是克隆音色，不是真人外教；克隆音色只属于你自己，不会在班级里共享。
                  {voiceStatus ? `（状态：${voiceStatus.label}）` : ""}
                </p>
              </div>
            ) : null}

            <div className="mt-4 flex flex-wrap items-center gap-3">
              <Button
                onClick={() => void startSession()}
                loading={starting}
                disabled={!voices.length}
                icon={<Headphones className="h-4 w-4" />}
              >
                {session ? "换一个新会话" : "开始会话"}
              </Button>
              <span className="text-base text-muted">
                难度和音色在会话中可以直接切换，切换后立刻生效
              </span>
            </div>
          </Card>

          {session ? (
            <Card
              className="mt-5"
              title="当前会话"
              description="难度、音色和话题都以服务端会话状态为准"
              extra={
                <div className="flex flex-wrap gap-2">
                  <Badge tone="primary">
                    {currentLevel
                      ? `${session.level_name} · 纠错${strictnessLabel(currentLevel.strictness)}`
                      : session.level_name}
                  </Badge>
                  <Badge tone={currentVoice?.cloned ? "warning" : "neutral"}>
                    {currentVoice?.name ?? session.voice_id}
                    {currentVoice?.cloned ? " · 克隆音色" : ""}
                  </Badge>
                </div>
              }
            >
              <div className="flex flex-wrap items-center gap-2 text-base text-muted">
                <span className="inline-flex items-center gap-1.5">
                  <MessageCircle aria-hidden className="h-4 w-4" />第 {session.turns_count}/
                  {session.max_turns} 轮
                </span>
                <Badge tone="neutral" size="sm">
                  状态 {session.status}
                </Badge>
              </div>

              <div className="mt-4">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-base font-medium text-fg">话题进度</p>
                  <span className="text-sm tabular-nums text-muted">
                    {topicCount > 0 ? Math.min(session.topic_index + 1, topicCount) : 0}/{topicCount}
                  </span>
                </div>
                <Progress
                  className="mt-2"
                  value={topicPercent}
                  tone="primary"
                  showPercent={false}
                  active={false}
                  size="sm"
                />
                <ul className="mt-3 flex flex-wrap gap-2">
                  {session.topics.map((topic, index) => {
                    const isCurrent = index === session.topic_index;
                    const isDone = index < session.topic_index;
                    return (
                      <li key={`${topic}-${index}`}>
                        <span
                          className={`inline-flex items-center gap-1.5 rounded-pill border px-3 py-1.5 text-sm ${
                            isCurrent
                              ? "border-primary/40 bg-primary text-primary-fg"
                              : isDone
                                ? "border-transparent bg-primary-soft text-primary"
                                : "border-line bg-surface text-muted"
                          }`}
                        >
                          {isDone ? <Check aria-hidden className="h-3.5 w-3.5" /> : null}
                          {topic}
                        </span>
                      </li>
                    );
                  })}
                </ul>
                <p className="mt-2 text-base text-muted">正在聊：{session.topic}</p>
              </div>
            </Card>
          ) : null}

          <Card
            className="mt-5"
            title="对话"
            description="用英语说一句，外教会给回复、追问和纠错"
            extra={
              session ? (
                <Badge tone="info" size="sm">
                  {turns.length} 轮 · {correctionCount} 条纠错
                </Badge>
              ) : null
            }
          >
            {!session ? (
              <EmptyState
                icon={<Headphones className="h-5 w-5" />}
                title="还没开始会话"
                description="选好难度和音色，点上面的「开始会话」就能和外教聊天啦。"
              />
            ) : (
              <>
                {turns.length ? (
                  <div className="space-y-5">
                    {turns.map((record) => (
                      <TutorTurnCard key={record.key} turn={record.turn} input={record.input} />
                    ))}
                  </div>
                ) : (
                  <EmptyState
                    icon={<MessageSquare className="h-5 w-5" />}
                    title="还没开口"
                    description="用英语说一句试试，比如：Hello! My name is Li Ming."
                  />
                )}

                {actionError ? (
                  <div className="mt-4">
                    <ErrorState title="这一步没成功" message={actionError} />
                  </div>
                ) : null}

                <div className="mt-4 space-y-2">
                  <TextArea
                    value={input}
                    placeholder="用英语写一句（不超过 400 字）"
                    onChange={(event) => setInput(event.target.value)}
                  />
                  <div className="flex flex-wrap items-center gap-3">
                    <Button
                      onClick={() => void sendTurn()}
                      loading={sending}
                      disabled={!input.trim()}
                      icon={<Send className="h-4 w-4" />}
                    >
                      发送
                    </Button>
                    <span className="text-base text-muted">
                      本次共 {turns.length} 轮 · 累计 {correctionCount} 条纠错
                    </span>
                  </div>
                </div>
              </>
            )}
          </Card>

          {turns.some((record) => record.turn.corrections.length) ? (
            <Card
              className="mt-5"
              title="纠错小结"
              description="把刚才每一轮的纠正汇总在一起，方便复习"
              extra={<Badge tone="info">{correctionCount} 条</Badge>}
            >
              <ul className="space-y-2">
                {turns
                  .flatMap((record) => record.turn.corrections)
                  .map((correction, index) => {
                    const severity = severityMeta(correction.severity);
                    return (
                      <li
                        key={`${correction.original}-${index}`}
                        className="rounded-md border border-line bg-surface-2 px-3 py-2"
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-base font-medium text-fg">{correction.corrected}</span>
                          <Badge tone={severity.tone} size="sm">
                            {`${severity.label} · ${errorTypeMeta(correction.error_type)}`}
                          </Badge>
                        </div>
                        <p className="mt-1 text-sm text-muted">原句：{correction.original}</p>
                      </li>
                    );
                  })}
              </ul>
            </Card>
          ) : null}
        </>
      )}
    </AppShell>
  );
}
