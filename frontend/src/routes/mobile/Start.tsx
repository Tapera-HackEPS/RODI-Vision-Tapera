import { type FormEvent, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../../api/client";
import type { Inspection } from "../../api/types";

const HELP_KEY = "rodi.helpHidden";
const STEPS = [
  "Escribe la matrícula y empieza.",
  "Por cada rueda: foto del flanco y fotos del dibujo con una moneda de 1 € (o la tarjeta).",
  "Marca los daños tocando el dibujo del coche.",
  "Abre el informe y compártelo con el cliente.",
];

export function HowItWorks() {
  const [hidden, setHidden] = useState(() => localStorage.getItem(HELP_KEY) === "1");
  if (hidden) return <Link to="/m/guia" className="help-link">Cómo funciona</Link>;
  return (
    <section className="card howto">
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h2 style={{ margin: 0 }}>Cómo funciona</h2>
        <button type="button" className="link-btn" style={{ flex: "none" }}
          onClick={() => { localStorage.setItem(HELP_KEY, "1"); setHidden(true); }}>Ocultar</button>
      </div>
      <ol>{STEPS.map((s) => <li key={s}>{s}</li>)}</ol>
      <Link to="/m/guia">Ver la guía completa</Link>
    </section>
  );
}

export function Start() {
  const nav = useNavigate();
  const [plate, setPlate] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [recent, setRecent] = useState<Inspection[]>([]);
  useEffect(() => { api.listInspections().then((l) => setRecent(l.filter((i) => i.status === "open").slice(0, 5))).catch(() => {}); }, []);

  async function start(e: FormEvent) {
    e.preventDefault();
    try { nav(`/m/inspections/${(await api.createInspection(plate.trim() || null)).id}`); }
    catch (err) { setError((err as Error).message); }
  }

  return (
    <main className="screen stack">
      <h1>Nueva recepción</h1>
      <HowItWorks />
      <form onSubmit={start} className="stack">
        <div>
          <label htmlFor="plate">Matrícula</label>
          <input id="plate" className="plate-input" value={plate} onChange={(e) => setPlate(e.target.value.toUpperCase())}
            placeholder="1234 ABC" autoCapitalize="characters" autoComplete="off" maxLength={16} />
        </div>
        {error && <p className="error" role="alert">{error}</p>}
        <button type="submit" className="primary wide">Empezar recepción</button>
      </form>
      {recent.length > 0 && (
        <section className="stack">
          <h2>Seguir con una recepción abierta</h2>
          {recent.map((i) => (
            <Link key={i.id} to={`/m/inspections/${i.id}`} className="card listlink">
              <span><b>{i.plate || "Sin matrícula"}</b><br />
                <span className="muted">{new Date(i.created_at).toLocaleTimeString("es-ES", { hour: "2-digit", minute: "2-digit" })} · {i.tyres.filter((t) => t.light).length}/4 neumáticos</span>
              </span><span aria-hidden="true">›</span>
            </Link>
          ))}
        </section>
      )}
    </main>
  );
}
