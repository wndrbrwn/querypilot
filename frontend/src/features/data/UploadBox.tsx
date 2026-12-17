import { useRef, useState } from "react";

import { useUploadFile } from "./hooks";

export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
const ALLOWED = [".csv", ".xlsx"];

/** 서버가 최종 검증하지만, 명백한 실수는 전송 전에 걸러 냅니다. */
export function validateFile(file: File): string | null {
  const name = file.name.toLowerCase();
  if (name.endsWith(".xlsm")) return "매크로가 포함된 파일(.xlsm)은 업로드할 수 없습니다.";
  if (!ALLOWED.some((ext) => name.endsWith(ext))) return "CSV(.csv) 또는 Excel(.xlsx) 파일만 업로드할 수 있습니다.";
  if (file.size === 0) return "빈 파일입니다.";
  if (file.size > MAX_UPLOAD_BYTES) return "파일은 최대 10MB까지 업로드할 수 있습니다.";
  return null;
}

export function UploadBox({ workspaceId }: { workspaceId: string }) {
  const upload = useUploadFile(workspaceId);
  const inputRef = useRef<HTMLInputElement>(null);
  const [localError, setLocalError] = useState<string | null>(null);

  const onChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const problem = validateFile(file);
    setLocalError(problem);
    if (!problem) {
      upload.mutate(file, {
        onSettled: () => {
          if (inputRef.current) inputRef.current.value = "";
        },
      });
    } else if (inputRef.current) {
      inputRef.current.value = "";
    }
  };

  const error = localError ?? upload.error?.message ?? null;

  return (
    <div className="space-y-2 rounded-md border border-slate-200 bg-white p-4">
      <label htmlFor="data-file" className="text-sm font-medium text-slate-700">
        CSV / Excel 파일 업로드
      </label>
      <input
        id="data-file"
        ref={inputRef}
        type="file"
        accept=".csv,.xlsx"
        onChange={onChange}
        disabled={upload.isPending}
        className="block w-full text-sm text-slate-600 file:mr-3 file:rounded-md file:border-0 file:bg-indigo-50 file:px-3 file:py-1.5 file:text-sm file:font-medium file:text-indigo-700 hover:file:bg-indigo-100"
      />
      <p className="text-xs text-slate-500">
        .csv, .xlsx · 최대 10MB · 최대 50,000행 / 60컬럼. 매크로 파일(.xlsm)은 지원하지 않습니다.
      </p>
      {upload.isPending && <p className="text-sm text-slate-500">업로드하고 분석하는 중...</p>}
      {error && (
        <p role="alert" className="text-sm text-red-600">
          {error}
        </p>
      )}
    </div>
  );
}
