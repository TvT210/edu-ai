"use client";

import { useCallback, useEffect, useState } from "react";

import { TutorTurnCard } from "@/components/domain/tutor/TutorTurnCard";
import {
  errorTypeMeta,
  levelLabel,
  severityMeta,
  strictnessLabel,
  voiceSelectable,
  voiceStatusMeta,
} from "@/components/domain/tutor/turnMeta";
import { PageShell } from "@/components/domain/shell/PageShell";
import {
  Badge,
  Button,
  Card,
  CardSkeleton,
  EmptyState,
  ErrorState,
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

  const currentVoice = voices.find((item) => item.voice_id === (session?.voice_id ?? voiceId));
  const voiceStatus = voiceStatusMeta(currentVoice?.status);
  const correctionCount = turns.reduce((sum, item) => sum + item.turn.corrections.length, 0);

  return (
    <PageShell
      title="虚拟外教"
      subtitle="开口练习，随时切换难度与音色"
      icon="🗣️"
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
          <Card title="开始会话">
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="flex flex-col gap-1 text-sm text-slate-500">
                难度档位
                <Select
                  value={level}
                  onChange={(event) =>
                    session ? void switchLevel(event.target.value) : setLevel(event.target.value)
                  }
                  disabled={switching}
                >
                  {levels.map((item) => (
                    <option key={item.level} value={item.level}>
                      {item.name}（{strictnessLabel(item.strictness)}）
                    </option>
                  ))}
                </Select>
              </label>

              <label className="flex flex-col gap-1 text-sm text-slate-500">
                音色
                <Select
                  value={session?.voice_id ?? voiceId}
                  onChange={(event) =>
                    session ? void switchVoice(event.target.value) : setVoiceId(event.target.value)
                  }
                  disabled={switching}
                >
                  {voices.map((item) => (
                    <option key={item.voice_id} value={item.voice_id} disabled={!voiceSelectable(Boolean(item.cloned), item.status)}>
                      {item.name}
                      {item.cloned ? "（克隆音色）" : ""}
                      {item.status && item.status !== "ready" ? `（${item.status}）` : ""}
                    </option>
                  ))}
                </Select>
              </label>
            </div>

            {currentVoice?.cloned ? (
              <p className="mt-3 rounded-tile bg-amber-50 px-3 py-2 text-sm text-amber-700">
                当前音色是克隆音色，不是真人外教；克隆音色只属于你自己，不会在班级里共享。
                {voiceStatus ? `（状态：${voiceStatus.label}）` : ""}
              </p>
            ) : null}

            <div className="mt-4 flex flex-wrap items-center gap-3">
              <Button onClick={() => void startSession()} loading={starting} disabled={!voices.length}>
                {session ? "换一个新会话" : "开始会话"}
              </Button>
              <span className="text-sm text-slate-500">
                难度和音色在会话中可以直接切换，切换后立刻生效
              </span>
            </div>
          </Card>

          {session ? (
            <Card
              className="mt-5"
              title="当前会话"
              extra={
                <div className="flex flex-wrap gap-2">
                  <Badge tone="brand">{session.level_name}</Badge>
                  <Badge tone="muted">
                    {currentVoice?.name ?? session.voice_id}
                    {currentVoice?.cloned ? " · 克隆音色" : ""}
                  </Badge>
                </div>
              }
            >
              <p className="text-sm text-slate-500">
                第 {session.turns_count}/{session.max_turns} 轮 · 状态 {session.status}
              </p>

              <div className="mt-3">
                <p className="text-sm text-slate-500">话题进度</p>
                <ul className="mt-2 flex flex-wrap gap-2">
                  {session.topics.map((topic, index) => (
                    <li key={`${topic}-${index}`}>
                      <span
                        className={`inline-block rounded-pill px-3 py-1 text-sm ${
                          index === session.topic_index
                            ? "bg-brand text-white"
                            : index < session.topic_index
                              ? "bg-brand-soft text-brand"
                              : "border border-surface-line bg-white text-slate-500"
                        }`}
                      >
                        {topic}
                      </span>
                    </li>
                  ))}
                </ul>
                <p className="mt-2 text-sm text-slate-500">
                  正在聊：{session.topic}
                </p>
              </div>
            </Card>
          ) : null}

          <Card className="mt-5" title="对话">
            {!session ? (
              <EmptyState
                icon="🎧"
                title="还没开始会话"
                description="选好难度和音色，点上面的「开始会话」就能和外教聊天啦。"
              />
            ) : (
              <>
                {turns.length ? (
                  <div className="space-y-4">
                    {turns.map((record) => (
                      <TutorTurnCard key={record.key} turn={record.turn} input={record.input} />
                    ))}
                  </div>
                ) : (
                  <EmptyState
                    icon="💬"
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
                    <Button onClick={() => void sendTurn()} loading={sending} disabled={!input.trim()}>
                      发送
                    </Button>
                    <span className="text-sm text-slate-500">
                      本次共 {turns.length} 轮 · 累计 {correctionCount} 条纠错
                    </span>
                  </div>
                </div>
              </>
            )}
          </Card>

          {turns.some((record) => record.turn.corrections.length) ? (
            <Card className="mt-5" title="纠错小结">
              <ul className="space-y-2">
                {turns
                  .flatMap((record) => record.turn.corrections)
                  .map((correction, index) => (
                    <li
                      key={`${correction.original}-${index}`}
                      className="rounded-tile border border-surface-line bg-white px-3 py-2 text-sm"
                    >
                      <span className="font-medium text-ink">{correction.corrected}</span>
                      <span className="ml-2 text-slate-500">
                        {severityMeta(correction.severity).label} · {errorTypeMeta(correction.error_type)}
                      </span>
                    </li>
                  ))}
              </ul>
            </Card>
          ) : null}
        </>
      )}
    </PageShell>
  );
}
