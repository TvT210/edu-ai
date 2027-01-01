"use client";

import { useRef, useState } from "react";

import { Upload } from "lucide-react";

/**
 * 文件选择：显示已选文件名，可选限制类型。
 * 上传走 `api.upload`（multipart），不在这里拼请求。
 */
export function FilePicker({
  label,
  accept,
  hint,
  onPick,
}: {
  label: string;
  accept?: string;
  hint?: string;
  onPick: (file: File) => void;
}) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [name, setName] = useState("");

  return (
    <div className="flex flex-col gap-1.5 text-sm text-muted">
      <span>{label}</span>
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          className="tap inline-flex items-center gap-2 rounded-pill border border-dashed border-line-strong bg-surface-2 px-4 py-2.5 text-base text-fg transition-colors hover:border-primary/60 hover:bg-primary-soft"
        >
          <Upload aria-hidden className="h-4 w-4 text-primary" />
          选择文件
        </button>
        <span className="truncate text-base text-muted">{name || "未选择"}</span>
      </div>
      {hint ? <span className="text-xs text-subtle">{hint}</span> : null}
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (!file) return;
          setName(file.name);
          onPick(file);
        }}
      />
    </div>
  );
}
