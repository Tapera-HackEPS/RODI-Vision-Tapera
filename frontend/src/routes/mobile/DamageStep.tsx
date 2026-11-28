import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { Damage, Vocab } from "../../api/types";
import { useInspection } from "../../app/useInspection";
import { CarDiagram, type Highlight } from "../../components/CarDiagram";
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

function DamageSheet({ zone, vocab, onSave, onClose }: {
  zone: string; vocab: Vocab; onClose: () => void;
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
        <div style={{ marginTop: 12 }}>
          <PhotoInput kind="damage" label={photo ? "Foto añadida ✓" : "Añadir foto (opcional)"} primary={false} onFiles={(f) => setPhoto(f[0])} />
        </div>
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
  useEffect(() => { api.vocab().then(setVocab).catch((e) => setActionError(e.message)); }, []);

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
      <button type="button" className="wide" disabled title="Disponible pronto">Subir vídeo 360° (próximamente)</button>
      {actionError && <p className="error" role="alert">{actionError}</p>}
      {notice && <p className="error" role="status">{notice}</p>}

      {data.damages.length === 0 ? (
        <p className="muted">Sin daños marcados. Si el coche está bien, ve directamente al informe.</p>
      ) : (
        <ol className="damage-list">
          {data.damages.map((d) => (
            <li key={d.id} className="card">
              <b>{title(d)}</b>
              <div className="muted">{vocab.types[d.type] ?? d.type} · {vocab.severities[d.severity] ?? d.severity}</div>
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

      {zone && (
        <DamageSheet zone={zone} vocab={vocab} onClose={() => setZone(null)}
          onSave={async (d, photo) => {
            const created = await api.addDamage(inspectionId, { zone, ...d });
            setZone(null); // the damage exists now: never offer to save it twice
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
