import { useRef } from "react";

/** Native camera at full resolution (no getUserMedia). */
export function PhotoInput({ kind, label, multiple = false, onFiles, disabled, primary = true }: {
  kind: string; label: string; multiple?: boolean; onFiles: (f: File[]) => void; disabled?: boolean; primary?: boolean;
}) {
  const ref = useRef<HTMLInputElement>(null);
  return (
    <>
      <button type="button" className={`${primary ? "primary " : ""}wide`} disabled={disabled} onClick={() => ref.current?.click()}>
        {label}
      </button>
      <input
        ref={ref} type="file" accept="image/*" capture="environment" multiple={multiple} hidden
        data-testid={`photo-input-${kind}`}
        onChange={(e) => {
          const files = Array.from(e.target.files ?? []).slice(0, 3);
          e.target.value = "";
          if (files.length) onFiles(files);
        }}
      />
    </>
  );
}
