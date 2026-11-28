import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { Damage, Frame, Vocab } from "../../api/types";
import { clock } from "../../app/labels";
import { useInspection } from "../../app/useInspection";
import { CarDiagram, type Highlight } from "../../components/CarDiagram";
import { FrameTagger } from "../../components/FrameTagger";
import { PhotoInput } from "../../components/PhotoInput";

export const AI_PENDING = "Sugerencia de IA — pendiente de confirmación";

function Chips({ options, value, onChange }: { options: Record<string, string>; value: string; onChange: (v: string) => void }) {
  return (
    <div className="chips">
      {Object.entries(options).map(([k, label]) => (
        <button key={k} type="button" className="chip" aria-pressed={value === k} onClick={() => onChange(k)}>{label}</button>
      ))}
    </div>
  );
}

function DamageSheet({ zone, vocab, withPhoto = true, onSave, onClose }: {
  zone: string; vocab: Vocab; withPhoto?: boolean; onClose: () => void;
  onSave: (d: { type: string; severity: string; location_note: string | null }, photo: File | null) => Promise<void>;
}) {
  const [type, setType] = useState("");
  const [severity, setSeverity] = useState("unknown");
  const [note, setNote] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const title = vocab.zones[zone] ?? zone;

  async function save() {
    if (!type) { setError("Elige qué tipo de daño es."); return; }
    setBusy(true); setError(null);
    try { await onSave({ type, severity, location_note: note.trim() || null }, photo); }
    catch (e) { setError((e as Error).message); setBusy(false); }
  }

  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <div className="sheet" role="dialog" aria-modal="true" aria-labelledby="sheet-title" onClick={(e) => e.stopPropagation()}>
        <h2 id="sheet-title">{title}</h2>
        <label>Tipo de daño</label>
        <Chips options={vocab.types} value={type} onChange={setType} />
        <label>Gravedad</label>
        <Chips options={vocab.severities} value={severity} onChange={setSeverity} />
        <label htmlFor="note">Dónde exactamente (opcional)</label>
        <input id="note" value={note} onChange={(e) => setNote(e.target.value)} placeholder="ej. esquina derecha, bajo el faro" maxLength={120} />
        {withPhoto && (
          <div style={{ marginTop: 12 }}>
            <PhotoInput kind="damage" label={photo ? "Foto añadida ✓" : "Añadir foto (opcional)"} primary={false} onFiles={(f) => setPhoto(f[0])} />
          </div>
        )}
        {error && <p className="error" role="alert">{error}</p>}
        <div className="row" style={{ marginTop: 14 }}>
          <button type="button" onClick={onClose}>Cancelar</button>
          <button type="button" className="primary" disabled={busy} onClick={save}>Guardar daño</button>
        </div>
      </div>
    </div>
  );
}

export function DamageStep({ inspectionId }: { inspectionId: string }) {
  const { data, error, reload } = useInspection(inspectionId);
  const [vocab, setVocab] = useState<Vocab | null>(null);
  const [zone, setZone] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [frames, setFrames] = useState<Frame[]>([]);
  const [videoBusy, setVideoBusy] = useState(false);
  const [videoNotice, setVideoNotice] = useState<string | null>(null);
  const [tagging, setTagging] = useState<Frame | null>(null);
  const [fromFrame, setFromFrame] = useState<{ frame: Frame; point: [number, number] | null } | null>(null);
  useEffect(() => { api.vocab().then(setVocab).catch((e) => setActionError(e.message)); }, []);
  useEffect(() => { api.frames(inspectionId).then(setFrames).catch(() => setFrames([])); }, [inspectionId]);

  async function video(files: File[]) {
    setVideoBusy(true); setVideoNotice(null); setActionError(null);
    try {
      const r = await api.uploadVideo(inspectionId, files[0]);
      setFrames(r.frames);
      const n = r.damages.length;
      setVideoNotice(r.ai === "error"
        ? `La IA no ha podido analizar el vídeo (${r.warnings[0] ?? "error desconocido"}). Toca un fotograma para marcar los daños a mano, o vuelve a subirlo.`
        : r.ai === "off"
        ? "Vídeo listo. Toca un fotograma donde veas un daño para marcarlo."
        : n ? `La IA ha encontrado ${n} posible${n > 1 ? "s" : ""} daño${n > 1 ? "s" : ""}: revísalo${n > 1 ? "s" : ""} abajo. Toca un fotograma para añadir otro.`
          : "La IA no ha visto daños. Revisa los fotogramas y toca uno si ves algo.");
      await reload();
    } catch (e) { setActionError((e as Error).message); } finally { setVideoBusy(false); }
  }

  const highlights = useMemo(() => {
    const h: Record<string, Highlight> = {};
    for (const d of data?.damages ?? []) {
      if (d.status === "confirmed" || h[d.zone] !== "confirmed") h[d.zone] = d.status === "confirmed" ? "confirmed" : "suggested";
    }
    return h;
  }, [data]);

  async function act(fn: () => Promise<unknown>) {
    setActionError(null);
    try { await fn(); await reload(); } catch (e) { setActionError((e as Error).message); }
  }

  if (!data || !vocab) return <main className="screen">{error || actionError ? <p className="error">{error || actionError}</p> : <p className="muted">Cargando…</p>}</main>;
  const title = (d: Damage) => `${vocab.zones[d.zone] ?? d.zone}${d.location_note ? `, ${d.location_note}` : ""}`;

  return (
    <main className="screen stack">
      <h1>Daños de carrocería</h1>
      <p className="muted" style={{ margin: 0 }}>Toca la zona del coche donde está el daño. El frontal está arriba.</p>
      <CarDiagram highlights={highlights} labels={vocab.zones} onZoneTap={setZone} selected={zone} />
      <div>
        <label htmlFor="zone-list">O elige la zona en una lista</label>
        <select id="zone-list" value="" onChange={(e) => e.target.value && setZone(e.target.value)}>
          <option value="">Elegir zona…</option>
          {Object.entries(vocab.groups).map(([g, zs]) => (
            <optgroup key={g} label={g.charAt(0).toUpperCase() + g.slice(1)}>
              {zs.map((z) => <option key={z} value={z}>{vocab.zones[z] ?? z}</option>)}
            </optgroup>
          ))}
        </select>
      </div>
      <section className="card stack" aria-labelledby="video-title">
        <b id="video-title">Vuelta de 360° en vídeo</b>
        <p className="muted" style={{ margin: 0 }}>Graba el coche entero dando una vuelta despacio, a unos 2 metros, sin cortar.</p>
        {videoBusy ? (
          <p className="row muted" aria-live="polite" style={{ flex: "none", margin: 0 }}><span className="spinner" /> Analizando el vídeo… puede tardar un minuto.</p>
        ) : (
          <div className="row">
            <PhotoInput kind="video-record" accept="video/*" label={frames.length ? "Grabar otra vez" : "Grabar vuelta 360°"}
              primary={!frames.length} onFiles={video} />
            <PhotoInput kind="video-upload" accept="video/*" capture={false} label="Subir vídeo" primary={false} onFiles={video} />
          </div>
        )}
        {videoNotice && <p className="video-notice" role="status">{videoNotice}</p>}
        {frames.length > 0 && (
          <div className="frame-strip">
            {frames.map((f) => (
              <button key={f.media_id} type="button" className="frame-thumb" aria-label={`Fotograma ${clock(f.t)}`} onClick={() => setTagging(f)}>
                <img src={`/api/media/${f.media_id}`} alt="" loading="lazy" />
                <span>{clock(f.t)}</span>
              </button>
            ))}
          </div>
        )}
      </section>
      {actionError && <p className="error" role="alert">{actionError}</p>}
      {notice && <p className="error" role="status">{notice}</p>}

      {data.damages.length === 0 ? (
        <p className="muted">Sin daños marcados. Si el coche está bien, ve directamente al informe.</p>
      ) : (
        <ol className="damage-list">
          {data.damages.map((d) => (
            <li key={d.id} className="card">
              <div className="damage-row">
                {(d.zoom_media_id || d.overview_media_id) && (
                  <img className="damage-thumb" src={`/api/media/${d.zoom_media_id || d.overview_media_id}`} alt={title(d)} />
                )}
                <div>
                  <b>{title(d)}</b>
                  <div className="muted">{vocab.types[d.type] ?? d.type} · {vocab.severities[d.severity] ?? d.severity}{d.confidence ? ` · Seguridad: ${vocab.confidences[d.confidence] ?? d.confidence}` : ""}</div>
                  {d.description && <div>{d.description}</div>}
                  {d.video_t0 != null && (
                    <div className="muted">Se ve en {clock(d.video_t0)}{d.video_t1 != null && Math.floor(d.video_t1) !== Math.floor(d.video_t0) ? `–${clock(d.video_t1)}` : ""}</div>
                  )}
                </div>
              </div>
              {d.status === "pending" && <div className="pending-tag">{d.source === "ai" ? AI_PENDING : vocab.statuses.pending}</div>}
              <div className="row" style={{ marginTop: 8 }}>
                {d.status === "pending" && (
                  <button type="button" className="primary" onClick={() => act(() => api.patchDamage(d.id, { status: "confirmed" }))}>Confirmar</button>
                )}
                <button type="button" className="danger" onClick={() => act(() => api.deleteDamage(d.id))}>Borrar</button>
              </div>
            </li>
          ))}
        </ol>
      )}

      <div className="actionbar">
        <Link className="btn" to={`/m/inspections/${inspectionId}`}>Volver al coche</Link>
        <Link className="btn primary" to={`/m/inspections/${inspectionId}/report`}>Ver informe</Link>
      </div>

      {tagging && (
        <FrameTagger frame={tagging} vocab={vocab} onClose={() => setTagging(null)}
          onPick={(z, point) => { setFromFrame({ frame: tagging, point }); setTagging(null); setZone(z); }} />
      )}

      {zone && (
        <DamageSheet withPhoto={!fromFrame} zone={zone} vocab={vocab} onClose={() => { setZone(null); setFromFrame(null); }}
          onSave={async (d, photo) => {
            const frame = fromFrame ? { frame_id: fromFrame.frame.media_id, ...(fromFrame.point ? { point: fromFrame.point } : {}) } : {};
            const created = await api.addDamage(inspectionId, { zone, ...d, ...frame });
            setZone(null); setFromFrame(null); // the damage exists now: never offer to save it twice
            setNotice(null);
            if (photo) {
              try { await api.damagePhoto(created.id, photo); }
              catch (e) { setNotice(`Daño guardado, pero la foto no se ha subido: ${(e as Error).message}`); }
            }
            await reload();
          }} />
      )}
    </main>
  );
}
