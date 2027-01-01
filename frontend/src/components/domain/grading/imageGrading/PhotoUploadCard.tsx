"use client";

import { useRef, useState } from "react";
import type { ChangeEvent, DragEvent } from "react";

import { Camera, ImagePlus, RefreshCw, Upload } from "lucide-react";

import { Button, Card, EmptyState, Field, Progress, Select } from "@/components/ui";

import { formatBytes } from "./imageGradingMeta";
import { useImagePreview } from "./useImagePreview";

const SUBJECTS = ["数学", "物理", "化学", "生物", "语文", "英语"];

const GRADES = ["七年级", "八年级", "九年级", "高一", "高二", "高三"];

/**
 * 上传卡：拍照 / 选图 / 拖拽三种方式都收，然后本地预览。
 *
 * 为什么先预览再上传：手机拍的照片常常有反光、歪斜，
 * 让同学在上传前看一眼原图，比上传后被模型误识别省事得多。
 */
export function PhotoUploadCard({
  file,
  onFileChange,
  subject,
  onSubjectChange,
  grade,
  onGradeChange,
  onSubmit,
  submitting = false,
  progress = 0,
}: {
  file: File | null;
  onFileChange: (file: File | null) => void;
  subject: string;
  onSubjectChange: (subject: string) => void;
  grade: string;
  onGradeChange: (grade: string) => void;
  onSubmit: (file: File, subject: string, grade: string) => void;
  submitting?: boolean;
  progress?: number;
}) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);
  const previewUrl = useImagePreview(file);

  const takeFile = (next: File | undefined) => {
    if (!next) return;
    if (!next.type.startsWith("image/")) return;
    onFileChange(next);
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
    takeFile(event.dataTransfer?.files?.[0]);
  };

  const handleInput = (event: ChangeEvent<HTMLInputElement>) => {
    takeFile(event.target.files?.[0]);
    // 允许重选同一个文件
    event.target.value = "";
  };

  return (
    <Card
      title="拍照上传作业"
      description="拍下或选择作业图片，AI 会识别题目和你的作答并批改"
      extra={<span className="text-sm text-muted">支持 JPG / PNG，单张 10 MB 以内</span>}
    >
      <div className="grid gap-5 lg:grid-cols-2">
        <div className="grid gap-3">
          {file && previewUrl ? (
            <div className="rounded-md border border-line bg-surface-2 p-3">
              <img
                src={previewUrl}
                alt="作业图片预览"
                className="max-h-72 w-full rounded-md border border-line bg-surface object-contain"
              />
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <span className="min-w-0 flex-1 truncate text-base text-fg">{file.name}</span>
                <span className="text-sm text-muted">{formatBytes(file.size)}</span>
                <Button
                  size="sm"
                  variant="ghost"
                  icon={<RefreshCw className="h-4 w-4" />}
                  onClick={() => onFileChange(null)}
                >
                  换一张
                </Button>
              </div>
            </div>
          ) : (
            <EmptyState
              icon={<Camera className="h-5 w-5" />}
              title="还没有选择图片"
              description="点下面的按钮拍照或从相册选图，也可以直接把图片拖到这里。"
              action={
                <Button
                  icon={<Camera className="h-4 w-4" />}
                  onClick={() => inputRef.current?.click()}
                  disabled={submitting}
                >
                  拍照 / 选择图片
                </Button>
              }
            />
          )}

          <div
            onDragOver={(event) => {
              event.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
            className={`flex items-center justify-center gap-2 rounded-md border border-dashed px-4 py-4 text-base transition-colors ${
              dragging
                ? "border-primary bg-primary-soft text-primary"
                : "border-line-strong bg-surface-2 text-muted"
            }`}
          >
            <ImagePlus aria-hidden className="h-4 w-4" />
            <span>把作业图片拖到这里</span>
          </div>

          <input
            ref={inputRef}
            type="file"
            accept="image/*"
            capture="environment"
            className="hidden"
            onChange={handleInput}
          />
        </div>

        <div className="grid content-start gap-4">
          <Field label="学科" required hint="默认数学，识别时按这个学科的口径判分">
            <Select value={subject} onChange={(event) => onSubjectChange(event.target.value)}>
              {SUBJECTS.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </Select>
          </Field>

          <Field label="年级" hint="可不填；填了更容易按年级难度讲评">
            <Select value={grade} onChange={(event) => onGradeChange(event.target.value)}>
              <option value="">不填</option>
              {GRADES.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </Select>
          </Field>

          {submitting ? <Progress value={progress} label="上传中" /> : null}

          <div className="flex flex-wrap items-center gap-3">
            <Button
              icon={<Upload className="h-4 w-4" />}
              loading={submitting}
              disabled={!file}
              onClick={() => {
                if (file) onSubmit(file, subject, grade);
              }}
            >
              开始批改
            </Button>
            <span className="text-sm text-muted">
              {file ? "识别大概要几十秒，可以先去喝口水" : "先选一张作业图片"}
            </span>
          </div>
        </div>
      </div>
    </Card>
  );
}
