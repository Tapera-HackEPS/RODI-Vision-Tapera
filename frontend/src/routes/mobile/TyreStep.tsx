import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { Position, Tyre } from "../../api/types";
import { POSITION_ES, ZONE3_ES, ZONES3, mm } from "../../app/labels";
import { CaptureGuide } from "../../components/CaptureGuide";
import { ManualTyreForm } from "../../components/ManualTyreForm";
import { PhotoInput } from "../../components/PhotoInput";
import { TrafficLight } from "../../components/TrafficLight";

type Stage = "sidewall" | "tread";

export function TyreStep({ inspectionId, position, initialStage = "sidewall" }: {
  inspectionId: string; position: Position; initialStage?: Stage;
}) {
  const [stage, setStage] = useState<Stage>(initialStage);
  const [tyre, setTyre] = useState<Tyre | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [manual, setManual] = useState(false);
  const [ocrFailed, setOcrFailed] = useState(false);
  const [reasons, setReasons] = useState<string[]>([]);

  useEffect(() => {
    api.getInspection(inspectionId)
      .then((i) => setTyre(i.tyres.find((t) => t.position === position) ?? null))
      .catch((e) => setError(e.message));
  }, [inspectionId, position]);

  const go = (s: Stage) => { setStage(s); setManual(false); setReasons([]); setOcrFailed(false); setError(null); };

  async function run<T>(fn: () => Promise<T>, done: (r: T) => void) {
    setBusy(true); setError(null);
    try { done(await fn()); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }

  const sidewall = (files: File[]) => run(() => api.uploadSidewall(inspectionId, position, files), (t) => {
    setTyre(t);
    const failed = t.l2?.status === "failed";
    setOcrFailed(failed); setManual(failed);
  });
  const tread = (files: File[]) => run(() => api.uploadTread(inspectionId, position, files), (r) => {
    setTyre(r.tyre); setReasons(r.status === "retake" ? r.reasons_es : []); setManual(false);
  });

  if (!tyre) return <main className="screen">{error ? <p className="error">{error}</p> : <p className="muted">Cargando…</p>}</main>;
  const hasDepth = ZONES3.some((z) => tyre[`depth_${z}`] != null);

  return (
    <main className="screen stack">
      <h1>{POSITION_ES[position]}</h1>
      <div className="tabs" role="tablist">
        {(["sidewall", "tread"] as Stage[]).map((s) => (
          <button key={s} role="tab" aria-selected={stage === s} className={stage === s ? "tab on" : "tab"} onClick={() => go(s)}>
            {s === "sidewall" ? "Flanco" : "Dibujo"}
          </button>
        ))}
      </div>

      {busy && <p className="row muted" aria-live="polite" style={{ flex: "none" }}><span className="spinner" /> Analizando…</p>}
      {error && <p className="error" role="alert">{error}</p>}

      {stage === "sidewall" && (
        <>
          <CaptureGuide kind="sidewall" />
          {ocrFailed && <p className="error">No se ha podido leer el flanco. Escribe la medida o repite la foto.</p>}
          {tyre.size_normalized && !manual && (
            <div className="card">
              <b style={{ fontSize: "1.2rem" }}>{tyre.size_normalized}</b>
              {tyre.size?.load_kg && <p className="muted" style={{ margin: 0 }}>Carga {tyre.size.load_kg} kg · hasta {tyre.size.speed_kmh} km/h</p>}
              {tyre.age_years != null && <p className="muted" style={{ margin: 0 }}>DOT {tyre.dot_code} · {tyre.age_years.toFixed(1)} años</p>}
              <p className="muted" style={{ margin: "6px 0 0" }}>{tyre.source_size === "manual" ? "Introducido a mano" : "Leído de la foto"}</p>
            </div>
          )}
          {manual ? (
            <ManualTyreForm inspectionId={inspectionId} tyre={tyre} mode="sidewall"
              initialSizeText={ocrFailed ? tyre.l2?.result?.raw_input || undefined : undefined}
              onSaved={(t) => { setTyre(t); setManual(false); setOcrFailed(false); }} />
          ) : (
            <button type="button" className="wide" onClick={() => setManual(true)}>
              {tyre.size_normalized ? "Corregir a mano" : "Introducir a mano"}
            </button>
          )}
          <div className="actionbar">
            <PhotoInput kind="sidewall" label={tyre.size_normalized ? "Repetir foto del flanco" : "Foto del flanco"}
              onFiles={sidewall} disabled={busy} primary={!tyre.size_normalized} />
            {tyre.size_normalized && <button className="primary" onClick={() => go("tread")}>Siguiente: dibujo</button>}
          </div>
        </>
      )}

      {stage === "tread" && (
        <>
          <CaptureGuide kind="tread" />
          {reasons.length > 0 && (
            <div className="card retake" role="alert">
              <b>Hay que repetir la foto</b>
              <ul>{reasons.map((r) => <li key={r}>{r}</li>)}</ul>
            </div>
          )}
          {hasDepth && !manual && (
            <div className="card" data-testid="tread-result">
              <div className="row" style={{ justifyContent: "space-between" }}>
                <b>Profundidad</b><span style={{ flex: "none" }}><TrafficLight light={tyre.light} /></span>
              </div>
              <div className="depths">
                {ZONES3.map((z) => (
                  <div key={z}>
                    <span className="muted">{ZONE3_ES[z]}</span>
                    <strong>{mm(tyre[`depth_${z}`])}</strong>
                    {tyre.borrowed_zones.includes(z) && <span className="muted">estimado</span>}
                  </div>
                ))}
              </div>
              <p className="muted" style={{ margin: 0 }}>{tyre.source_depth === "manual" ? "Introducido a mano" : "Medido con la tarjeta"}</p>
            </div>
          )}
          {manual ? (
            <ManualTyreForm inspectionId={inspectionId} tyre={tyre} mode="tread"
              onSaved={(t) => { setTyre(t); setManual(false); setReasons([]); }} />
          ) : (
            <button type="button" className="wide" onClick={() => setManual(true)}>
              {hasDepth ? "Corregir a mano" : "Introducir a mano"}
            </button>
          )}
          <div className="actionbar">
            <PhotoInput kind="tread" multiple disabled={busy} onFiles={tread} primary={!hasDepth}
              label={reasons.length || hasDepth ? "Repetir foto" : "Fotos del dibujo"} />
            {hasDepth && <Link className="btn primary" to={`/m/inspections/${inspectionId}`}>Volver al coche</Link>}
          </div>
        </>
      )}
    </main>
  );
}
