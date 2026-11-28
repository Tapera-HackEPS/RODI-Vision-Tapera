import { useCallback, useEffect, useState } from "react";
import { api } from "../../api/client";
import { IntakeLink } from "../../app/auth";
import type { Dashboard, Vocab } from "../../api/types";
import { Header } from "../../app/Header";
import { POSITION_ES, mm } from "../../app/labels";
import { CarDiagram } from "../../components/CarDiagram";
import { TrafficLight } from "../../components/TrafficLight";

const POLL_MS = 10_000;

function usePolledDashboard() {
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    try { setData(await api.dashboard()); setError(null); } catch (e) { setError((e as Error).message); }
  }, []);
  useEffect(() => {
    void load();
    const t = setInterval(() => { if (document.visibilityState !== "hidden") void load(); }, POLL_MS);
    const onVis = () => { if (document.visibilityState === "visible") void load(); };
    document.addEventListener("visibilitychange", onVis);
    return () => { clearInterval(t); document.removeEventListener("visibilitychange", onVis); };
  }, [load]);
  return { data, error };
}

function Kpi({ label, value, tone, hint }: { label: string; value: number; tone?: string; hint?: string }) {
  return (
    <div role="group" aria-label={label} className={`kpi${tone ? ` ${tone}` : ""}`}>
      <span className="kpi-value">{value}</span>
      <span className="kpi-label">{label}</span>
      {hint && <span className="kpi-hint">{hint}</span>}
    </div>
  );
}

const time = (iso: string) => new Date(iso).toLocaleTimeString("es-ES", { hour: "2-digit", minute: "2-digit" });

export function DashboardView() {
  const { data, error } = usePolledDashboard();
  const [vocab, setVocab] = useState<Vocab | null>(null);
  useEffect(() => { api.vocab().then(setVocab).catch(() => {}); }, []);

  if (!data) return <main className="dash">{error ? <p className="error">{error}</p> : <p className="muted">Cargando…</p>}</main>;
  const zoneName = (z: string) => vocab?.zones[z] ?? z;
  const zones = Object.entries(data.heatmap).sort((a, b) => b[1] - a[1]);
  const max = zones[0]?.[1] ?? 0;
  const k = data.kpis;
  const day = new Date(`${data.date}T12:00:00`).toLocaleDateString("es-ES", { weekday: "long", day: "numeric", month: "long" });

  return (
    <main className="dash">
      <div className="dash-head">
        <h1>Hoy, {day}</h1>
        {error && <span className="error">Sin conexión: datos de hace un momento</span>}
      </div>
      <section className="kpis" aria-label="Resumen del día">
        <Kpi label="Recepciones hoy" value={k.inspections} />
        <Kpi label="Neumáticos a sustituir" value={k.tyres_replace_or_illegal} tone="REPLACE" hint="Ilegal o menos de 3 mm" />
        <Kpi label="Neumáticos a planificar" value={k.tyres_plan} tone="PLAN" hint="Entre 3 y 4 mm" />
        <Kpi label="Daños registrados" value={k.damages} hint={k.pending_damages ? `${k.pending_damages} por verificar` : undefined} />
      </section>

      {k.inspections === 0 ? (
        <p className="card empty">Aún no hay recepciones hoy. Empieza una desde el móvil en modo recepción y aparecerá aquí.</p>
      ) : (
        <div className="dash-grid">
          <section className="card leads">
            <h2>Oportunidades de neumáticos</h2>
            {data.leads.length === 0 ? <p className="muted">Ningún neumático por debajo de 4 mm hoy.</p> : (
              <table aria-label="Neumáticos a cambiar o planificar">
                <thead><tr><th>Matrícula</th><th>Rueda</th><th className="num">Mínimo</th><th>Estado</th></tr></thead>
                <tbody>
                  {data.leads.map((l) => (
                    <tr key={`${l.inspection_id}-${l.position}`}>
                      <td className="plate-cell">{l.plate ?? "—"}</td><td>{POSITION_ES[l.position]}</td>
                      <td className="num">{mm(l.min_mm)}</td><td><TrafficLight light={l.light} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>

          <section className="card heat">
            <h2>Dónde aparecen los daños</h2>
            <CarDiagram highlights={{}} counts={data.heatmap} labels={vocab?.zones} />
            {max > 0 && (
              <div className="heat-legend" aria-hidden="true">
                <span>1</span><i /><span>{max}</span>
              </div>
            )}
            {zones.length === 0 ? <p className="muted">Sin daños registrados hoy.</p> : (
              <table aria-label="Zonas con más daños">
                <thead><tr><th>Zona</th><th className="num">Daños</th></tr></thead>
                <tbody>{zones.slice(0, 6).map(([z, n]) => <tr key={z}><td>{zoneName(z)}</td><td className="num">{n}</td></tr>)}</tbody>
              </table>
            )}
          </section>

          <section className="card inspections">
            <h2>Recepciones de hoy</h2>
            <table aria-label="Recepciones de hoy">
              <thead><tr><th>Hora</th><th>Matrícula</th><th>Neumáticos</th><th className="num">Daños</th><th>Estado</th><th></th></tr></thead>
              <tbody>
                {data.inspections.map((i) => (
                  <tr key={i.id}>
                    <td className="num">{time(i.created_at)}</td>
                    <td className="plate-cell">{i.plate ?? "—"}</td>
                    <td><TrafficLight light={i.worst_light} /></td>
                    <td className="num">{i.damage_count}</td>
                    <td>{i.status === "done" ? "Terminada" : "En curso"}</td>
                    <td className="links">
                      <a href={api.reportUrl(i.id)} target="_blank" rel="noreferrer" aria-label={`Informe de ${i.plate ?? "sin matrícula"}`}>Informe</a>
                      <IntakeLink id={i.id} label={`Hoja de taller de ${i.plate ?? "sin matrícula"}`}>Hoja de taller</IntakeLink>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </div>
      )}
    </main>
  );
}

export default function DashboardApp() {
  return (
    <>
      <Header view="dashboard"><span className="muted-light">Panel del taller</span></Header>
      <DashboardView />
    </>
  );
}
