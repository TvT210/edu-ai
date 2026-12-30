/** 与 docs/api-contract.md 对应的类型定义。契约变更时先改契约，再改这里。 */

export type HealthOut = {
  app: string;
  status: "up" | "down";
  providers: string[];
  default_provider: string | null;
  tools: string[];
};

export type ToolInfo = {
  name: string;
  version: string;
  description: string;
  input_schema: Record<string, unknown>;
  output_schema: Record<string, unknown>;
};

export type MaterialOut = {
  id: string;
  title: string;
  subject: string;
  filename: string;
  size: number;
  sha256: string;
  visibility: string;
  status: string;
  created_at: string;
};

export type SearchHitOut = {
  material_id: string;
  material_title: string;
  block_index: number;
  text: string;
  score: number;
  char_start: number;
  char_end: number;
};
