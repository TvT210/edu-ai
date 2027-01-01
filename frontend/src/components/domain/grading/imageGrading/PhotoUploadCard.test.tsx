import { fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { beforeAll, describe, expect, it, vi } from "vitest";

import { PhotoUploadCard } from "./PhotoUploadCard";

// jsdom 没有实现 object URL，上传预览必须自己补上
beforeAll(() => {
  Object.defineProperty(URL, "createObjectURL", {
    writable: true,
    value: vi.fn(() => "blob:mock-photo"),
  });
  Object.defineProperty(URL, "revokeObjectURL", { writable: true, value: vi.fn() });
});

function Harness() {
  const [file, setFile] = useState<File | null>(null);
  return (
    <PhotoUploadCard
      file={file}
      onFileChange={setFile}
      subject="数学"
      onSubjectChange={() => {}}
      grade=""
      onGradeChange={() => {}}
      onSubmit={() => {}}
    />
  );
}

function pickFile(name = "homework.png") {
  const input = document.querySelector('input[type="file"]') as HTMLInputElement;
  const file = new File(["x"], name, { type: "image/png" });
  fireEvent.change(input, { target: { files: [file] } });
}

describe("PhotoUploadCard", () => {
  it("选图后显示本地预览、文件名与大小", () => {
    render(<Harness />);
    expect(screen.getByText("还没有选择图片")).toBeInTheDocument();

    pickFile();

    expect(screen.getByAltText("作业图片预览")).toHaveAttribute("src", "blob:mock-photo");
    expect(screen.getByText("homework.png")).toBeInTheDocument();
    expect(screen.getByText("1 B")).toBeInTheDocument();
    expect(screen.queryByText("还没有选择图片")).not.toBeInTheDocument();
  });

  it("还没选图时不能提交", () => {
    render(<Harness />);
    expect(screen.getByRole("button", { name: "开始批改" })).toBeDisabled();
  });

  it("选好图后可以提交", () => {
    render(<Harness />);
    pickFile();
    expect(screen.getByRole("button", { name: "开始批改" })).toBeEnabled();
  });
});
