import { type FormEvent, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../api/client";
import { IntakeLink } from "../../app/auth";
import type { Vehicle } from "../../api/types";
import { useInspection } from "../../app/useInspection";

const FIELDS: [keyof Vehicle, string, string?][] = [
  ["make_model", "Vehículo", "ej. Toyota Corolla"], ["colour", "Color"], ["km", "Kilómetros"],
  ["order_no", "Nº de orden"], ["customer", "Cliente"],
];

export function ReportStep({ inspectionId }: { inspectionId: string }) {
  const { data, error } = useInspection(inspectionId);
  const nav = useNavigate();
  const [form, setForm] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [preview, setPreview] = useState(0);

  useEffect(() => {
    if (data) setForm(Object.fromEntries(FIELDS.map(([k]) => [k, data[k]?.toString() ?? ""])));
  }, [data]);

  const url = `${location.origin}${api.reportUrl(inspectionId)}`;

  async function save(e: FormEvent) {
    e.preventDefault();
    setErr(null); setMsg(null);
    const body: Partial<Vehicle> = {};
    for (const [k] of FIELDS) {
      const v = form[k]?.trim() ?? "";
      (body as Record<string, unknown>)[k] = v === "" ? null : k === "km" ? Number(v.replace(/\D/g, "")) : v;
    }
    try { await api.patchInspection(inspectionId, body); setMsg("Datos guardados"); setPreview((n) => n + 1); }
    catch (e2) { setErr((e2 as Error).message); }
  }

  async function share() {
    const text = `Informe de inspección ${data?.plate ?? ""}`.trim();
    try {
      if (navigator.share) await navigator.share({ title: text, text, url });
      else { await navigator.clipboard.writeText(url); setMsg("Enlace copiado"); }
    } catch { /* user closed the share sheet */ }
  }

  async function finish() {
    try { await api.patchInspection(inspectionId, { status: "done" }); nav("/m"); }
    catch (e) { setErr((e as Error).message); }
  }

  if (!data) return <main className="screen">{error ? <p className="error">{error}</p> : <p className="muted">Cargando…</p>}</main>;

  return (
    <main className="screen stack">
      <h1>Informe para el cliente</h1>
      <div className="row">
        <a className="btn primary" href={api.reportUrl(inspectionId)} target="_blank" rel="noreferrer">Abrir informe</a>
        <button type="button" onClick={share}>Compartir</button>
      </div>
      <IntakeLink id={inspectionId} className="btn wide">Hoja de taller</IntakeLink>
      <iframe key={preview} className="report-preview" title="Vista previa del informe" src={api.reportUrl(inspectionId)} />
      <form className="card" onSubmit={save}>
        <h2>Datos del vehículo (opcional)</h2>
        {FIELDS.map(([k, label, ph]) => (
          <div key={k}>
            <label htmlFor={`f-${k}`}>{label}</label>
            <input id={`f-${k}`} value={form[k] ?? ""} placeholder={ph} inputMode={k === "km" ? "numeric" : undefined}
              onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
          </div>
        ))}
        {err && <p className="error" role="alert">{err}</p>}
        {msg && <p className="muted" role="status">{msg}</p>}
        <button type="submit" className="wide" style={{ marginTop: 14 }}>Guardar datos</button>
      </form>
      <div className="actionbar">
        <button type="button" className="primary" onClick={finish}>Terminar recepción</button>
      </div>
    </main>
  );
}
