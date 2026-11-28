import { type FormEvent, useState } from "react";
import { api } from "../api/client";
import type { Position, Tyre, TyrePut } from "../api/types";
import { ZONE3_ES, ZONES3 } from "../app/labels";

export function ManualTyreForm({ inspectionId, tyre, mode, initialSizeText, onSaved }: {
  inspectionId: string; tyre: Tyre; mode: "sidewall" | "tread"; initialSizeText?: string; onSaved: (t: Tyre) => void;
}) {
  const [size, setSize] = useState(initialSizeText ?? tyre.size_normalized ?? "");
  const [dot, setDot] = useState(tyre.dot_code ?? "");
  const [depths, setDepths] = useState(() =>
    Object.fromEntries(ZONES3.map((z) => [z, tyre[`depth_${z}`]?.toString() ?? ""])) as Record<string, string>);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const body: TyrePut = {};
    if (mode === "sidewall") {
      if (size.trim() && size.trim() !== tyre.size_normalized) body.size_text = size.trim();
      if (dot.trim() && dot.trim() !== tyre.dot_code) body.dot_text = dot.trim();
    } else {
      for (const z of ZONES3) {
        const raw = depths[z].replace(",", ".").trim();
        if (raw === "") continue;
        const v = Number(raw);
        if (!Number.isFinite(v) || v < 0 || v > 20) {
          setError(`${ZONE3_ES[z]}: escribe una profundidad entre 0 y 20 mm.`);
          return;
        }
        // Only zones the receptionist changed: an untouched estimated zone must stay estimated.
        if (v !== tyre[`depth_${z}`]) body[`depth_${z}`] = v;
      }
    }
    setBusy(true); setError(null);
    try { onSaved(await api.putTyre(inspectionId, tyre.position as Position, body)); }
    catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }

  return (
    <form className="card" onSubmit={submit} noValidate>
      {mode === "sidewall" ? (
        <>
          <label htmlFor="size">Medida</label>
          <input id="size" value={size} onChange={(e) => setSize(e.target.value)} placeholder="205/55 R16 91V" autoCapitalize="characters" />
          <label htmlFor="dot">Fecha DOT (4 últimas cifras)</label>
          <input id="dot" value={dot} onChange={(e) => setDot(e.target.value)} placeholder="3423" inputMode="numeric" />
        </>
      ) : (
        <div className="row">
          {ZONES3.map((z) => (
            <div key={z}>
              <label htmlFor={`d-${z}`}>{ZONE3_ES[z]} (mm)</label>
              <input id={`d-${z}`} type="text" inputMode="decimal" autoComplete="off" placeholder="0,0"
                value={depths[z]} onChange={(e) => setDepths({ ...depths, [z]: e.target.value })} />
            </div>
          ))}
        </div>
      )}
      {error && <p className="error" role="alert">{error}</p>}
      <button type="submit" className="primary wide" style={{ marginTop: 14 }} disabled={busy}>Guardar</button>
    </form>
  );
}
