"use client";

import { useEffect, useState } from "react";

/**
 * 本地预览：object URL 必须在换图/卸载时 revoke，否则内存会一直涨。
 */
export function useImagePreview(file: File | null): string {
  const [url, setUrl] = useState("");

  useEffect(() => {
    if (!file) {
      setUrl("");
      return;
    }
    const objectUrl = URL.createObjectURL(file);
    setUrl(objectUrl);
    return () => {
      URL.revokeObjectURL(objectUrl);
    };
  }, [file]);

  return url;
}
