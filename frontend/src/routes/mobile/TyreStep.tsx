import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { Position, Tyre, Zone3 } from "../../api/types";
import { POSITION_ES, ZONE3_ES, ZONES3, mm } from "../../app/labels";
import { CaptureGuide } from "../../components/CaptureGuide";
import { LiveCamera } from "../../components/LiveCamera";
import { ManualTyreForm } from "../../components/ManualTyreForm";
import { PhotoInput } from "../../components/PhotoInput";
import { TrafficLight } from "../../components/TrafficLight";

type Stage = "sidewall" | "tread";
type Method = "card" | "coin";
const METHOD_KEY = "rodi.treadMethod";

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
  const [method, setMethodState] = useState<Method>(() => (localStorage.getItem(METHOD_KEY) === "card" ? "card" : "coin"));
  const [liveZone, setLiveZone] = useState<Zone3 | null>(null);
  const [liveSidewall, setLiveSidewall] = useState(false);
  const [zoneReasons, setZoneReasons] = useState<Partial<Record<Zone3, string[]>>>({});
  const setMethod = (m: Method) => { localStorage.setItem(METHOD_KEY, m); setMethodState(m); setReasons([]); setZoneReasons({}); };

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
  const tread = (files: File[]) => run(() => api.uploadTread(inspectionId, position, files, { method: "card" }), (r) => {
    setTyre(r.tyre); setReasons(r.status === "retake" ? r.reasons_es : []); setManual(false);
  });
  const coin = (zone: Zone3, files: File[]) =>
    run(() => api.uploadTread(inspectionId, position, files.slice(0, 1), { method: "coin", zones: [zone] }), (r) => {
      setTyre(r.tyre); setManual(false);
      setZoneReasons((prev) => ({ ...prev, [zone]: r.status === "retake" ? r.reasons_es : [] }));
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
          {liveSidewall && (
            <LiveCamera title="Flanco" guide="sidewall" onClose={() => setLiveSidewall(false)}
              onCapture={(f) => { setLiveSidewall(false); void sidewall([f]); }} />
          )}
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
            <button type="button" className={`wide${tyre.size_normalized ? "" : " primary"}`} disabled={busy}
              onClick={() => setLiveSidewall(true)}>
              {!tyre.size_normalized ? "Cámara en directo" : !tyre.dot_code ? "Foto del DOT" : "Repetir"}
            </button>
            <PhotoInput kind="sidewall" label="Subir foto" onFiles={sidewall} disabled={busy} primary={false} capture={false} />
            {tyre.size_normalized && <button className="primary" onClick={() => go("tread")}>Siguiente: dibujo</button>}
          </div>
        </>
      )}

      {stage === "tread" && (
        <>
          <div className="segmented" role="radiogroup" aria-label="Cómo medir el dibujo">
            {(["coin", "card"] as Method[]).map((m) => (
              <button key={m} type="button" role="radio" aria-checked={method === m} className={method === m ? "on" : ""}
                onClick={() => setMethod(m)}>{m === "coin" ? "Moneda 1 €" : "Tarjeta"}</button>
            ))}
          </div>
          <CaptureGuide kind={method === "coin" ? "coin" : "tread"} />
          {liveZone && (
            <LiveCamera title={ZONE3_ES[liveZone]} onClose={() => setLiveZone(null)}
              onCapture={(f) => { const z = liveZone; setLiveZone(null); void coin(z, [f]); }} />
          )}
          {method === "coin" && (
            <div className="coin-slots">
              {ZONES3.map((z) => (
                <div key={z} className="card coin-slot" data-testid={`coin-${z}`}>
                  <div className="row" style={{ justifyContent: "space-between" }}>
                    <b style={{ flex: "none" }}>{ZONE3_ES[z]}</b>
                    <strong style={{ flex: "none" }}>{mm(tyre[`depth_${z}`])}</strong>
                  </div>
                  {(zoneReasons[z] ?? []).map((r) => <p key={r} className="retake-line">{r}</p>)}
                  <button type="button" className={`wide${tyre[`depth_${z}`] == null ? " primary" : ""}`} disabled={busy}
                    onClick={() => setLiveZone(z)}>
                    {tyre[`depth_${z}`] == null ? "Cámara en directo" : "Repetir con la cámara en directo"}
                  </button>
                  <PhotoInput kind={`coin-${z}`} disabled={busy} primary={false} capture={false}
                    label="Subir foto" onFiles={(f) => coin(z, f)} />
                </div>
              ))}
            </div>
          )}
          {method === "card" && reasons.length > 0 && (
            <div className="card retake" role="alert">
              <b>Hay que repetir la foto</b>
              <ul>{reasons.map((r) => <li key={r}>{r}</li>)}</ul>
            </div>
          )}
          {method === "coin" && hasDepth && !manual && (
            <div className="card row" style={{ justifyContent: "space-between" }} data-testid="coin-summary">
              <span style={{ flex: "none" }}>Estado del neumático</span>
              <span style={{ flex: "none" }}><TrafficLight light={tyre.light} /></span>
            </div>
          )}
          {method === "card" && hasDepth && !manual && (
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
              <p className="muted" style={{ margin: 0 }}>{tyre.source_depth === "manual" ? "Introducido a mano" : tyre.l3?.engine === "coin-1eur" ? "Medido con la moneda" : "Medido con la tarjeta"}</p>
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
            {method === "card" && (
              <PhotoInput kind="tread" multiple disabled={busy} onFiles={tread} primary={!hasDepth}
                label={reasons.length || hasDepth ? "Repetir foto" : "Fotos del dibujo"} />
            )}
            {(hasDepth || method === "coin") && (
              <Link className={`btn${hasDepth ? " primary" : ""}`} to={`/m/inspections/${inspectionId}`}>Volver al coche</Link>
            )}
          </div>
        </>
      )}
    </main>
  );
}
