import { Link } from "react-router-dom";
import type { Tyre } from "../../api/types";
import { LIGHT_ES, POSITION_ES } from "../../app/labels";
import { useInspection } from "../../app/useInspection";

function tyreState(t: Tyre): { label: string; cls: string } {
  if (t.light) return { label: LIGHT_ES[t.light], cls: t.light };
  if (t.size_normalized) return { label: "Falta el dibujo", cls: "half" };
  return { label: "Sin empezar", cls: "todo" };
}

export function InspectionHub({ inspectionId }: { inspectionId: string }) {
  const { data, error } = useInspection(inspectionId);
  if (!data) return <main className="screen">{error ? <p className="error">{error}</p> : <p className="muted">Cargando…</p>}</main>;
  const base = `/m/inspections/${inspectionId}`;
  const done = data.tyres.filter((t) => t.light).length;
  const pending = data.damages.filter((d) => d.status === "pending").length;

  return (
    <main className="screen stack">
      <div>
        <h1 className="plate">{data.plate || "Sin matrícula"}</h1>
        <p className="muted" style={{ margin: 0 }}>{done} de 4 neumáticos medidos. Toca una rueda para empezar.</p>
      </div>
      <div className="car-hub" aria-label="Neumáticos del vehículo, el frontal arriba">
        <div className="car-body" aria-hidden="true"><span>Frontal</span></div>
        {data.tyres.map((t) => {
          const s = tyreState(t);
          return (
            <Link key={t.position} to={`${base}/tyres/${t.position}`} className={`hub-tyre ${t.position} ${s.cls}`}
              aria-label={`${POSITION_ES[t.position]}: ${s.label}`}>
              <b>{t.position}</b>
              <span>{s.label}</span>
              {t.min_mm != null && <small>{t.min_mm.toFixed(1)} mm</small>}
            </Link>
          );
        })}
      </div>
      <Link to={`${base}/damages`} className="card listlink">
        <span><b>Daños de carrocería</b><br /><span className="muted">
          {data.damages.length ? `${data.damages.length} marcados${pending ? `, ${pending} por verificar` : ""}` : "Marca los daños en el diagrama"}
        </span></span><span aria-hidden="true">›</span>
      </Link>
      <div className="actionbar">
        <Link to={`${base}/report`} className="btn primary">Ver informe</Link>
      </div>
    </main>
  );
}
