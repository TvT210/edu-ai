"use client";

import { useCallback, useEffect, useState } from "react";

import {
  BookOpen,
  CheckCircle2,
  FileText,
  Search,
  Upload,
} from "lucide-react";

import { MaterialDetailPanel, type FocusRange } from "@/components/domain/materials/MaterialDetailPanel";
import {
  analyzeMaterial,
  fetchMaterialDetail,
  fetchMaterials,
  searchMaterials,
  uploadMaterial,
} from "@/components/domain/materials/materialsApi";
import type { MaterialAnalysis, MaterialDetail } from "@/components/domain/materials/types";
import { AppShell } from "@/components/domain/shell/AppShell";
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

const STATUS_LABEL: Record<
  string,
  { text: string; tone: "success" | "warning" | "danger" | "neutral" }
> = {
  parsed: { text: "已解析", tone: "success" },
  pending: { text: "解析中", tone: "warning" },
  failed: { text: "解析失败", tone: "danger" },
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
  const [focusRange, setFocusRange] = useState<FocusRange | null>(null);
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

  const openMaterial = async (materialId: string, focus?: FocusRange) => {
    setSelectedId(materialId);
    setFocusRange(focus ?? null);
    setDetail(null);
    setAnalysis(null);
    setAnalysisError("");
    setDetailError("");
    setDetailLoading(true);
    try {
      const { detail: loaded, blocks } = await fetchMaterialDetail(materialId);
      if (!loaded) {
        setDetailError("这份资料找不到了，可能已经被删除");
        return;
      }
      // 文本块可能来自单独接口，这里统一合并进详情，页面只认一份数据
      setDetail({ ...loaded, blocks: blocks.length ? blocks : loaded.blocks });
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
    <AppShell
      title="资料工作台"
      subtitle="上传、检索、整理解读你的学习资料"
      icon={<BookOpen className="h-5 w-5" />}
    >
      <div className="grid gap-5">
        <Card
          title="上传资料"
          description="支持 txt / md / csv / pdf，上传后会解析成可检索的文本块"
          extra={<Badge tone="primary">只有你能决定分享范围</Badge>}
        >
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

            {uploadError ? <ErrorState title="上传没成功" message={uploadError} /> : null}
            {uploadDone ? (
              <p
                role="status"
                className="flex items-center gap-2 rounded-md border border-success/25 bg-success-soft px-4 py-3 text-base text-success"
              >
                <CheckCircle2 aria-hidden className="h-4 w-4 shrink-0" />
                {uploadDone}
              </p>
            ) : null}

            <div>
              <Button
                onClick={() => void doUpload()}
                loading={uploading}
                disabled={!file}
                icon={<Upload className="h-4 w-4" />}
              >
                上传
              </Button>
            </div>
          </div>
        </Card>

        <div className="grid gap-5 lg:grid-cols-12">
          <div className="grid content-start gap-5 lg:col-span-5">
            <Card title="关键词检索" description="在所有资料的原文里找片段，并定位到出处">
              <div className="flex flex-wrap items-end gap-3">
                <div className="min-w-48 flex-1">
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
                <Button
                  onClick={() => void runSearch()}
                  loading={searching}
                  disabled={!query.trim()}
                  icon={<Search className="h-4 w-4" />}
                >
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
                <p className="mt-4 text-base text-muted">
                  输入关键词就能在所有资料里找原文片段。
                </p>
              ) : null}

              {searching ? (
                <div className="mt-4">
                  <CardSkeleton lines={2} />
                </div>
              ) : null}

              {!searching && hits !== null && !searchError ? (
                hits.length ? (
                  <ul className="mt-4 grid gap-3">
                    {hits.map((hit) => (
                      <li
                        key={`${hit.material_id}-${hit.block_index}-${hit.char_start}`}
                        className="enter rounded-md border border-line bg-surface-2 p-3"
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge
                            tone="primary"
                            icon={<FileText className="h-3.5 w-3.5" />}
                          >
                            {hit.material_title}
                          </Badge>
                          <Badge>
                            第 {hit.block_index + 1} 段 · 字符 {hit.char_start}-{hit.char_end}
                          </Badge>
                        </div>
                        <p className="mt-2 whitespace-pre-wrap text-base leading-relaxed text-fg">
                          {hit.text}
                        </p>
                        <div className="mt-2">
                          <Button
                            size="sm"
                            variant="soft"
                            onClick={() =>
                              void openMaterial(hit.material_id, {
                                start: hit.char_start,
                                end: hit.char_end,
                              })
                            }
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
                      icon={<Search className="h-5 w-5" />}
                      title="没找到相关片段"
                      description="换个关键词试试，或者先上传相关资料。"
                    />
                  </div>
                )
              ) : null}
            </Card>

            <Card
              title="我的资料"
              extra={<Badge>{materials?.length ?? 0} 份</Badge>}
            >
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
                <div className="grid gap-3">
                  <CardSkeleton lines={2} />
                  <CardSkeleton lines={2} />
                </div>
              ) : materials.length ? (
                <ul className="grid gap-3">
                  {materials.map((material, index) => {
                    const status = STATUS_LABEL[material.status] ?? {
                      text: material.status || "未知",
                      tone: "neutral" as const,
                    };
                    const active = selectedId === material.id;
                    return (
                      <li
                        key={material.id}
                        style={index ? { animationDelay: `${index * 60}ms` } : undefined}
                        className={`enter lift rounded-lg border p-4 ${
                          active
                            ? "border-primary/60 bg-primary-soft"
                            : "border-line bg-surface shadow-soft"
                        }`}
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge tone="primary">{material.subject}</Badge>
                          <Badge tone={status.tone}>{status.text}</Badge>
                          <Badge tone="info">
                            {VISIBILITY_LABEL[material.visibility] ?? material.visibility}
                          </Badge>
                          <span className="ml-auto text-sm text-muted">
                            {formatSize(material.size)}
                          </span>
                        </div>
                        <p className="mt-2 truncate text-base font-semibold text-fg">
                          {material.title}
                        </p>
                        <p className="mt-1 truncate text-sm text-muted">{material.filename}</p>
                        <div className="mt-3">
                          <Button
                            size="sm"
                            variant={active ? "primary" : "soft"}
                            onClick={() => void openMaterial(material.id)}
                            disabled={active && detailLoading}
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
                  icon={<FileText className="h-5 w-5" />}
                  title="还没有资料"
                  description="上传第一份笔记或讲义，就能在这里检索和整理。"
                />
              )}
            </Card>
          </div>

          <div className="lg:col-span-7">
            {selectedId ? (
              <MaterialDetailPanel
                detail={detail}
                loading={detailLoading}
                error={detailError}
                focusRange={focusRange}
                analysis={analysis}
                analyzing={analyzing}
                analysisError={analysisError}
                onRetry={() => void openMaterial(selectedId, focusRange ?? undefined)}
                onAnalyze={() => void runAnalyze()}
              />
            ) : (
              <Card
                title="资料详情"
                description="选一份资料查看文本块与 AI 整理结果"
              >
                <EmptyState
                  icon={<FileText className="h-5 w-5" />}
                  title="还没选资料"
                  description="从左边挑一份资料，或者先检索关键词再跳到命中位置。"
                />
              </Card>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
