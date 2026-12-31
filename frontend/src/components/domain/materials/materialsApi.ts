/**
 * 资料域的数据访问与形状归一。
 *
 * 为什么要归一：真实后端的「资料详情」是单个对象，文本块走单独接口
 * （GET /materials/{id}/blocks）；mock 层为了省事把 /materials/{id} 也返回成列表。
 * 页面只认归一后的形状，mock 与真实后端就能共用同一套组件。
 */

import { USE_MOCK, api } from "@/lib/api";
import type { MaterialBlockOut, MaterialOut, SearchHitOut } from "@/lib/types";
import type {
  DifficultPointView,
  DroppedPointView,
  KnowledgePointView,
  MaterialAnalysis,
  MaterialAnalysisResult,
  MaterialDetail,
} from "./types";

const BASE = "/api/v1/materials";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function asText(value: unknown, fallback = ""): string {
  return typeof value === "string" ? value : fallback;
}

function asNumber(value: unknown, fallback = 0): number {
  return typeof value === "number" && Number.isFinite(value) ? value : fallback;
}

function asTextList(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.filter((item): item is string => typeof item === "string");
}

/** 单条资料；形状不对就返回 null，不硬凑。 */
export function toMaterialOut(value: unknown): MaterialOut | null {
  if (!isRecord(value)) return null;
  const id = asText(value.id);
  if (!id) return null;
  return {
    id,
    title: asText(value.title),
    subject: asText(value.subject),
    filename: asText(value.filename),
    size: asNumber(value.size),
    sha256: asText(value.sha256),
    visibility: asText(value.visibility, "private"),
    status: asText(value.status),
    created_at: asText(value.created_at),
  };
}

/** 资料列表（真实后端返回数组，mock 也返回数组）。 */
export function toMaterialList(value: unknown): MaterialOut[] {
  const source = Array.isArray(value) ? value : [value];
  return source
    .map((item) => toMaterialOut(item))
    .filter((item): item is MaterialOut => item !== null);
}

/** 文本块：只认带 text 与字符区间的条目，避免把别的形状当块用。 */
export function toBlocks(value: unknown): MaterialBlockOut[] {
  if (!Array.isArray(value)) return [];
  const out: MaterialBlockOut[] = [];
  for (const item of value) {
    if (!isRecord(item)) continue;
    const text = asText(item.text);
    if (!text) continue;
    out.push({
      idx: asNumber(item.idx),
      page: asNumber(item.page),
      text,
      char_start: asNumber(item.char_start),
      char_end: asNumber(item.char_end),
    });
  }
  return out;
}

/**
 * 资料详情。
 * 兼容两种返回：对象（真实后端）与列表（mock）；详情里若自带 blocks 也一并收下。
 */
export function toMaterialDetail(value: unknown, materialId: string): MaterialDetail | null {
  const list = toMaterialList(value);
  const found = list.find((item) => item.id === materialId) ?? (list.length === 1 ? list[0] : null);
  if (!found) return null;
  const inline = isRecord(value) ? toBlocks(value.blocks) : [];
  return { ...found, blocks: inline };
}

/** 检索命中片段。 */
export function toSearchHits(value: unknown): SearchHitOut[] {
  if (!Array.isArray(value)) return [];
  const out: SearchHitOut[] = [];
  for (const item of value) {
    if (!isRecord(item)) continue;
    const materialId = asText(item.material_id);
    if (!materialId) continue;
    out.push({
      material_id: materialId,
      material_title: asText(item.material_title),
      block_index: asNumber(item.block_index),
      text: asText(item.text),
      score: asNumber(item.score),
      char_start: asNumber(item.char_start),
      char_end: asNumber(item.char_end),
    });
  }
  return out;
}

function toKnowledgePoints(value: unknown): KnowledgePointView[] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((item): KnowledgePointView[] => {
    if (!isRecord(item)) return [];
    return [
      {
        name: asText(item.name),
        summary: asText(item.summary),
        evidence: asTextList(item.evidence),
        difficulty: asText(item.difficulty, "基础"),
      },
    ];
  });
}

function toDifficultPoints(value: unknown): DifficultPointView[] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((item): DifficultPointView[] => {
    if (!isRecord(item)) return [];
    return [
      {
        point: asText(item.point) || asText(item.name),
        reason: asText(item.reason),
        evidence: asTextList(item.evidence),
      },
    ];
  });
}

function toDroppedPoints(value: unknown): DroppedPointView[] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((item): DroppedPointView[] => {
    if (!isRecord(item)) return [];
    return [
      {
        field: asText(item.field),
        name: asText(item.name),
        reason: asText(item.reason),
        quotes: asTextList(item.quotes),
      },
    ];
  });
}

/** AI 整理结果。 */
export function toAnalysis(value: unknown): MaterialAnalysis {
  const source = isRecord(value) ? value : {};
  const result = isRecord(source.result) ? source.result : {};
  const citationCheck = isRecord(result.citation_check) ? result.citation_check : {};
  const analysis: MaterialAnalysisResult = {
    summary: asText(result.summary),
    knowledge_points: toKnowledgePoints(result.knowledge_points),
    difficult_points: toDifficultPoints(result.difficult_points),
    suggestions: asTextList(result.suggestions),
    dropped_points: toDroppedPoints(citationCheck.dropped_points),
  };
  return {
    id: asText(source.id),
    material_id: asText(source.material_id),
    type: asText(source.type),
    provider: asText(source.provider),
    model: asText(source.model),
    prompt_version: asText(source.prompt_version),
    tool_version: asText(source.tool_version),
    status: asText(source.status),
    result: analysis,
    created_at: asText(source.created_at),
  };
}

/* ---------- 请求 ---------- */

export async function fetchMaterials(): Promise<MaterialOut[]> {
  const raw = await api.get<unknown>(BASE);
  return toMaterialList(raw);
}

export async function searchMaterials(query: string): Promise<SearchHitOut[]> {
  const raw = await api.get<unknown>(`${BASE}/search?q=${encodeURIComponent(query)}`);
  return toSearchHits(raw);
}

/**
 * 资料详情 + 文本块。
 *
 * 真实后端把文本块放在 /materials/{id}/blocks；详情自带 blocks 时直接用。
 * mock 层两个接口都返回资料列表，因此文本块常常取不到——这时退回到
 * 「检索命中片段」，它同样带字符区间，可以定位到出处。
 */
export async function fetchMaterialDetail(
  materialId: string,
): Promise<{ detail: MaterialDetail | null; blocks: MaterialBlockOut[] }> {
  const raw = await api.get<unknown>(`${BASE}/${materialId}`);
  const detail = toMaterialDetail(raw, materialId);
  let blocks = detail?.blocks ?? [];

  if (!blocks.length) {
    try {
      const blockRaw = await api.get<unknown>(`${BASE}/${materialId}/blocks`);
      blocks = toBlocks(blockRaw);
    } catch {
      blocks = [];
    }
  }

  if (!blocks.length && USE_MOCK) {
    // mock 没有按 id 提供文本块，用检索命中片段顶替（同样带字符区间）
    const hits = await searchMaterials(detail?.title ?? materialId);
    blocks = hits
      .filter((hit) => hit.material_id === materialId)
      .map((hit) => ({
        idx: hit.block_index,
        page: 0,
        text: hit.text,
        char_start: hit.char_start,
        char_end: hit.char_end,
      }));
  }

  return { detail, blocks };
}

export async function analyzeMaterial(materialId: string): Promise<MaterialAnalysis> {
  const raw = await api.post<unknown>(`${BASE}/${materialId}/analyze`, { type: "summarize" });
  return toAnalysis(raw);
}

/** 上传资料：multipart，字段与契约 §2 一致。 */
export async function uploadMaterial(input: {
  file: File;
  title: string;
  subject: string;
  visibility: string;
}): Promise<MaterialOut | null> {
  const form = new FormData();
  form.append("file", input.file);
  form.append("title", input.title);
  form.append("subject", input.subject);
  form.append("visibility", input.visibility);
  const raw = await api.upload<unknown>(`${BASE}/upload`, form);
  return toMaterialOut(raw);
}
