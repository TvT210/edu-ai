"use client";

import { useCallback, useEffect, useState } from "react";

import { PageShell } from "@/components/domain/shell/PageShell";
import {
  Badge,
  Button,
  Card,
  CardSkeleton,
  EmptyState,
  ErrorState,
  Field,
  FilePicker,
  Select,
  TextInput,
} from "@/components/ui";
import { ApiError } from "@/lib/api";
import type { MaterialOut, SearchHitOut } from "@/lib/types";

import {
  analyzeMaterial,
  fetchMaterialDetail,
  fetchMaterials,
  searchMaterials,
  uploadMaterial,
} from "@/components/domain/materials/materialsApi";
import type {
  MaterialAnalysis,
  MaterialDetail,
} from "@/components/domain/materials/types";

const SUBJECTS = ["数学", "语文", "英语", "物理", "化学", "生物", "通用"];

/** 可见范围：只允许私有 / 班级 / 学科，不提供公开到互联网。 */
const VISIBILITIES = [
  { value: "private", label: "只有我能看" },
  { value: "class", label: "班级可见" },
  { value: "subject", label: "学科可见" },
];

const VISIBILITY_LABEL: Record<string, string> = {
  private: "私有",
  class: "班级可见",
  subject: "学科可见",
};

const STATUS_LABEL: Record<string, { text: string; tone: "ok" | "warn" | "muted" }> = {
  parsed: { text: "已解析", tone: "ok" },
  pending: { text: "解析中", tone: "warn" },
  failed: { text: "解析失败", tone: "muted" },
};

function formatSize(size: number): string {
  if (!size) return "0 B";
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / 1024 / 1024).toFixed(1)} MB`;
}

export default function MaterialsPage() {
  const [materials, setMaterials] = useState<MaterialOut[] | null>(null);
  const [listError, setListError] = useState("");

  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<SearchHitOut[] | null>(null);
  const [searchError, setSearchError] = useState("");
  const [searching, setSearching] = useState(false);

  const [selectedId, setSelectedId] = useState("");
  const [focusCharStart, setFocusCharStart] = useState<number | null>(null);
  const [detail, setDetail] = useState<MaterialDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [analysis, setAnalysis] = useState<MaterialAnalysis | null>(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysisError, setAnalysisError] = useState("");

  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [subject, setSubject] = useState("数学");
  const [visibility, setVisibility] = useState("private");
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState("");
  const [uploadDone, setUploadDone] = useState("");

  const loadMaterials = useCallback(async () => {
    setListError("");
    try {
      setMaterials(await fetchMaterials());
    } catch (err) {
      setListError(err instanceof ApiError ? err.message : "资料列表加载失败，请稍后再试");
      setMaterials([]);
    }
  }, []);

  useEffect(() => {
    void loadMaterials();
  }, [loadMaterials]);

  const runSearch = async () => {
    const keyword = query.trim();
    if (!keyword) return;
    setSearching(true);
    setSearchError("");
    setHits(null);
    try {
      setHits(await searchMaterials(keyword));
    } catch (err) {
      setSearchError(err instanceof ApiError ? err.message : "检索没成功，请稍后再试");
      setHits([]);
    } finally {
      setSearching(false);
    }
  };

  const openMaterial = async (materialId: string, focusCharStart?: number) => {
    setSelectedId(materialId);
    setFocusCharStart(focusCharStart ?? null);
    setDetail(null);
    setAnalysis(null);
    setAnalysisError("");
    setDetailError("");
    setDetailLoading(true);
    try {
      const { detail: loaded } = await fetchMaterialDetail(materialId);
      if (!loaded) {
        setDetailError("这份资料找不到了，可能已经被删除");
        return;
      }
      setDetail(loaded);
    } catch (err) {
      setDetailError(err instanceof ApiError ? err.message : "资料详情加载失败，请稍后再试");
    } finally {
      setDetailLoading(false);
    }
  };

  const runAnalyze = async () => {
    if (!detail) return;
    setAnalyzing(true);
    setAnalysisError("");
    setAnalysis(null);
    try {
      setAnalysis(await analyzeMaterial(detail.id));
    } catch (err) {
      setAnalysisError(err instanceof ApiError ? err.message : "AI 整理没成功，请稍后再试");
    } finally {
      setAnalyzing(false);
    }
  };

  const doUpload = async () => {
    if (!file) {
      setUploadError("先选一个文件再上传");
      return;
    }
    setUploading(true);
    setUploadError("");
    setUploadDone("");
    try {
      const uploaded = await uploadMaterial({
        file,
        title: title.trim() || file.name,
        subject,
        visibility,
      });
      setUploadDone(
        uploaded ? `《${uploaded.title}》上传好了，正在解析` : "资料上传好了，正在解析",
      );
      setFile(null);
      setTitle("");
      await loadMaterials();
    } catch (err) {
      setUploadError(err instanceof ApiError ? err.message : "上传没成功，请稍后再试");
    } finally {
      setUploading(false);
    }
  };

  return (
    <PageShell title="资料工作台" subtitle="上传、检索、整理解读你的学习资料" icon="📚">
      <Card title="上传资料" extra={<Badge tone="muted">只有你能决定分享范围</Badge>}>
        <div className="grid gap-4">
          <FilePicker
            label="选择文件"
            accept=".txt,.md,.markdown,.csv,.pdf"
            hint="支持 txt / md / csv / pdf，上传后会解析成可检索的文本块"
            onPick={(picked) => {
              setFile(picked);
              if (!title.trim()) setTitle(picked.name);
              setUploadDone("");
            }}
          />

          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="资料标题">
              <TextInput
                value={title}
                placeholder="例如：二次函数笔记"
                onChange={(event) => setTitle(event.target.value)}
              />
            </Field>
            <Field label="学科">
              <Select value={subject} onChange={(event) => setSubject(event.target.value)}>
                {SUBJECTS.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </Select>
            </Field>
          </div>

          <Field label="可见范围" hint="不能公开到互联网，只能自己、班级或同学科看到">
            <Select
              value={visibility}
              onChange={(event) => setVisibility(event.target.value)}
            >
              {VISIBILITIES.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </Select>
          </Field>

          {uploadError ? (
            <ErrorState title="上传没成功" message={uploadError} />
          ) : null}
          {uploadDone ? (
            <p className="rounded-card bg-emerald-50 px-4 py-3 text-base text-emerald-700">
              {uploadDone}
            </p>
          ) : null}

          <div>
            <Button onClick={() => void doUpload()} loading={uploading} disabled={!file}>
              上传
            </Button>
          </div>
        </div>
      </Card>

      <Card className="mt-5" title="关键词检索">
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-56 flex-1">
            <Field label="要找的内容">
              <TextInput
                value={query}
                placeholder="例如：对称轴公式"
                onChange={(event) => setQuery(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") void runSearch();
                }}
              />
            </Field>
          </div>
          <Button onClick={() => void runSearch()} loading={searching} disabled={!query.trim()}>
            搜索
          </Button>
        </div>

        {searchError ? (
          <div className="mt-4">
            <ErrorState
              title="检索没成功"
              message={searchError}
              action={
                <Button size="sm" variant="soft" onClick={() => void runSearch()}>
                  重试
                </Button>
              }
            />
          </div>
        ) : null}

        {!searchError && hits === null && !searching ? (
          <p className="mt-4 text-sm text-slate-500">输入关键词就能在所有资料里找原文片段。</p>
        ) : null}

        {searching ? (
          <div className="mt-4">
            <CardSkeleton lines={2} />
          </div>
        ) : null}

        {!searching && hits !== null && !searchError ? (
          hits.length ? (
            <ul className="mt-4 space-y-3">
              {hits.map((hit) => (
                <li
                  key={`${hit.material_id}-${hit.block_index}-${hit.char_start}`}
                  className="rounded-card border border-surface-line bg-white px-4 py-3"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="brand">{hit.material_title}</Badge>
                    <Badge tone="muted">
                      第 {hit.block_index + 1} 段 · 字符 {hit.char_start}-{hit.char_end}
                    </Badge>
                  </div>
                  <p className="mt-2 text-base leading-relaxed text-ink">{hit.text}</p>
                  <div className="mt-3">
                    <Button
                      size="sm"
                      variant="soft"
                      onClick={() => void openMaterial(hit.material_id, hit.char_start)}
                    >
                      跳到这份资料
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <div className="mt-4">
              <EmptyState
                icon="🔍"
                title="没找到相关片段"
                description="换个关键词试试，或者先上传相关资料。"
              />
            </div>
          )
        ) : null}
      </Card>

      <Card className="mt-5" title="我的资料">
        {listError ? (
          <ErrorState
            title="资料列表没加载出来"
            message={listError}
            action={
              <Button size="sm" variant="soft" onClick={() => void loadMaterials()}>
                重试
              </Button>
            }
          />
        ) : materials === null ? (
          <div className="space-y-2">
            <CardSkeleton lines={2} />
            <CardSkeleton lines={2} />
          </div>
        ) : materials.length ? (
          <ul className="space-y-3">
            {materials.map((material) => {
              const status = STATUS_LABEL[material.status] ?? {
                text: material.status || "未知",
                tone: "muted" as const,
              };
              return (
                <li
                  key={material.id}
                  className="rounded-card border border-surface-line bg-white px-4 py-3"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="brand">{material.subject}</Badge>
                    <Badge tone={status.tone}>{status.text}</Badge>
                    <Badge tone="muted">
                      {VISIBILITY_LABEL[material.visibility] ?? material.visibility}
                    </Badge>
                    <span className="ml-auto text-sm text-slate-500">{formatSize(material.size)}</span>
                  </div>
                  <p className="mt-2 text-base font-semibold text-ink">{material.title}</p>
                  <p className="mt-1 text-sm text-slate-500">{material.filename}</p>
                  <div className="mt-3">
                    <Button
                      size="sm"
                      variant="soft"
                      onClick={() => void openMaterial(material.id)}
                      disabled={selectedId === material.id && detailLoading}
                    >
                      查看内容
                    </Button>
                  </div>
                </li>
              );
            })}
          </ul>
        ) : (
          <EmptyState
            icon="📄"
            title="还没有资料"
            description="上传第一份笔记或讲义，就能在这里检索和整理。"
          />
        )}
      </Card>

      {selectedId ? (
        <Card
          className="mt-5"
          title={detail ? detail.title : "资料内容"}
          extra={
            detail ? (
              <Button size="sm" onClick={() => void runAnalyze()} loading={analyzing}>
                AI 整理
              </Button>
            ) : null
          }
        >
          {detailLoading ? (
            <CardSkeleton lines={4} />
          ) : detailError ? (
            <ErrorState
              title="资料没打开"
              message={detailError}
              action={
                <Button size="sm" variant="soft" onClick={() => void openMaterial(selectedId)}>
                  重试
                </Button>
              }
            />
          ) : detail ? (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone="brand">{detail.subject}</Badge>
                <Badge tone="muted">
                  {VISIBILITY_LABEL[detail.visibility] ?? detail.visibility}
                </Badge>
                <Badge tone="muted">{detail.filename}</Badge>
              </div>

              <section className="mt-4">
                <h3 className="mb-2 text-base font-semibold text-ink">文本块</h3>
                {detail.blocks.length ? (
                  <ul className="space-y-3">
                    {detail.blocks.map((block) => {
                      // 从检索结果跳进来时，把命中位置所在的块标出来
                      const focused =
                        focusCharStart !== null &&
                        block.char_start <= focusCharStart &&
                        focusCharStart < block.char_end;
                      return (
                        <li
                          key={`${block.idx}-${block.char_start}`}
                          className={`rounded-card border px-4 py-3 ${
                            focused
                              ? "border-brand bg-brand-soft"
                              : "border-surface-line bg-white"
                          }`}
                        >
                          <div className="flex flex-wrap items-center gap-2">
                            <Badge tone="muted">第 {block.idx + 1} 段</Badge>
                            {block.page > 0 ? <Badge tone="muted">第 {block.page} 页</Badge> : null}
                            <Badge tone="muted">
                              字符 {block.char_start}-{block.char_end}
                            </Badge>
                            {focused ? <Badge tone="brand">检索命中位置</Badge> : null}
                          </div>
                          <p className="mt-2 whitespace-pre-wrap text-base leading-relaxed text-ink">
                            {block.text}
                          </p>
                        </li>
                      );
                    })}
                  </ul>
                ) : (
                  <EmptyState
                    icon="🧱"
                    title="这份资料还没有文本块"
                    description="解析完成后就能在这里看到可定位的原文片段。"
                  />
                )}
              </section>

              <section className="mt-5">
                <h3 className="mb-2 text-base font-semibold text-ink">AI 整理</h3>
                {analysisError ? (
                  <ErrorState
                    title="AI 整理没成功"
                    message={analysisError}
                    action={
                      <Button size="sm" variant="soft" onClick={() => void runAnalyze()}>
                        重试
                      </Button>
                    }
                  />
                ) : analyzing ? (
                  <CardSkeleton lines={3} />
                ) : analysis ? (
                  <div className="space-y-4">
                    <div className="rounded-card border border-surface-line bg-white px-4 py-3">
                      <div className="mb-1 flex items-center gap-2">
                        <Badge tone="warn">AI 生成</Badge>
                        <span className="text-sm text-slate-500">摘要</span>
                      </div>
                      <p className="text-base leading-relaxed text-ink">
                        {analysis.result.summary || "这次没整理出摘要。"}
                      </p>
                    </div>

                    {analysis.result.knowledge_points.length ? (
                      <div>
                        <p className="mb-2 text-sm text-slate-500">知识点</p>
                        <ul className="space-y-3">
                          {analysis.result.knowledge_points.map((point, index) => (
                            <li
                              key={`${point.name}-${index}`}
                              className="rounded-card border border-surface-line bg-white px-4 py-3"
                            >
                              <div className="flex flex-wrap items-center gap-2">
                                <Badge tone="warn">AI 生成</Badge>
                                <span className="text-base font-semibold text-ink">{point.name}</span>
                                {point.difficulty ? (
                                  <Badge tone="muted">{point.difficulty}</Badge>
                                ) : null}
                              </div>
                              {point.summary ? (
                                <p className="mt-2 text-base text-ink">{point.summary}</p>
                              ) : null}
                              {point.evidence.length ? (
                                <ul className="mt-2 space-y-1">
                                  {point.evidence.map((quote, quoteIndex) => (
                                    <li
                                      key={`${quote}-${quoteIndex}`}
                                      className="rounded-tile bg-surface px-3 py-2 text-sm text-slate-600"
                                    >
                                      原文：{quote}
                                    </li>
                                  ))}
                                </ul>
                              ) : null}
                            </li>
                          ))}
                        </ul>
                      </div>
                    ) : null}

                    {analysis.result.difficult_points.length ? (
                      <div>
                        <p className="mb-2 text-sm text-slate-500">疑难点</p>
                        <ul className="space-y-2">
                          {analysis.result.difficult_points.map((point, index) => (
                            <li
                              key={`${point.point}-${index}`}
                              className="rounded-card border border-surface-line bg-white px-4 py-3"
                            >
                              <div className="flex flex-wrap items-center gap-2">
                                <Badge tone="warn">AI 生成</Badge>
                                <span className="text-base font-semibold text-ink">{point.point}</span>
                              </div>
                              {point.reason ? (
                                <p className="mt-1 text-sm text-slate-600">{point.reason}</p>
                              ) : null}
                              {point.evidence.map((quote, quoteIndex) => (
                                <p
                                  key={`${quote}-${quoteIndex}`}
                                  className="mt-1 rounded-tile bg-surface px-3 py-2 text-sm text-slate-600"
                                >
                                  原文：{quote}
                                </p>
                              ))}
                            </li>
                          ))}
                        </ul>
                      </div>
                    ) : null}

                    {analysis.result.suggestions.length ? (
                      <div>
                        <p className="mb-2 text-sm text-slate-500">学习建议</p>
                        <ul className="space-y-1">
                          {analysis.result.suggestions.map((suggestion, index) => (
                            <li key={`${suggestion}-${index}`} className="text-base text-ink">
                              · {suggestion}
                            </li>
                          ))}
                        </ul>
                      </div>
                    ) : null}

                    {analysis.result.dropped_points.length ? (
                      <p className="rounded-card bg-amber-50 px-4 py-3 text-sm text-amber-700">
                        有 {analysis.result.dropped_points.length} 条结论在原文里找不到依据，已经剔除了。
                      </p>
                    ) : null}
                  </div>
                ) : (
                  <p className="text-sm text-slate-500">
                    点右上角「AI 整理」，让 AI 把这份资料的知识点和疑难点理一遍。
                  </p>
                )}
              </section>
            </>
          ) : null}
        </Card>
      ) : null}
    </PageShell>
  );
}
