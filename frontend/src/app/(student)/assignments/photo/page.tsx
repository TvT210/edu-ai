"use client";

import { useState } from "react";

import { Camera } from "lucide-react";

import {
  ImageGradingResultCard,
  ImageGradingWaitingCard,
  PhotoUploadCard,
  useImageGrading,
} from "@/components/domain/grading/imageGrading";
import { AppShell } from "@/components/domain/shell/AppShell";
import { Button, ErrorState } from "@/components/ui";

/**
 * 图片批改页：拍照上传 → 判分打分 + 讲解解析 + 举一反三。
 *
 * 形态参考作业帮 / 学而思：一张作业照片进去，
 * 出来的是「这次考了多少分、错在哪、接下来练什么」。
 */
export default function PhotoGradingPage() {
  const grading = useImageGrading();
  const [file, setFile] = useState<File | null>(null);
  const [subject, setSubject] = useState("数学");
  const [grade, setGrade] = useState("");

  const resetAll = () => {
    grading.reset();
    setFile(null);
    setSubject("数学");
    setGrade("");
  };

  return (
    <AppShell
      title="拍照批改"
      subtitle="拍下作业，AI 判分并逐题讲解"
      icon={<Camera className="h-5 w-5" />}
      actions={
        grading.result ? (
          <Button
            variant="secondary"
            icon={<Camera className="h-4 w-4" />}
            onClick={resetAll}
          >
            再拍一张
          </Button>
        ) : undefined
      }
    >
      <div className="grid gap-5">
        {grading.error ? (
          <ErrorState
            title="这次没批改完"
            message={grading.error}
            action={
              <Button size="sm" variant="soft" onClick={resetAll}>
                再试一次
              </Button>
            }
          />
        ) : null}

        {grading.result ? (
          <ImageGradingResultCard result={grading.result} />
        ) : grading.phase === "polling" ? (
          <ImageGradingWaitingCard stage={grading.stage} />
        ) : (
          <PhotoUploadCard
            file={file}
            onFileChange={setFile}
            subject={subject}
            onSubjectChange={setSubject}
            grade={grade}
            onGradeChange={setGrade}
            onSubmit={(image, pickedSubject, pickedGrade) =>
              void grading.submit(image, pickedSubject, pickedGrade)
            }
            submitting={grading.phase === "uploading"}
            progress={grading.progress}
          />
        )}
      </div>
    </AppShell>
  );
}
