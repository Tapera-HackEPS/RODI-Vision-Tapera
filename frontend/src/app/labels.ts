import type { Light, Position, Zone3 } from "../api/types";

export const POSITION_ES: Record<Position, string> = {
  FL: "Delantera izquierda", FR: "Delantera derecha", RL: "Trasera izquierda", RR: "Trasera derecha",
};
export const LIGHT_ES: Record<Light, string> = { ILLEGAL: "Ilegal", REPLACE: "Sustituir", PLAN: "Planificar", OK: "Correcto" };
export const ZONE3_ES: Record<Zone3, string> = { inner: "Interior", centre: "Centro", outer: "Exterior" };
export const ZONES3: Zone3[] = ["inner", "centre", "outer"];
export const mm = (v: number | null | undefined) => (v == null ? "—" : `${v.toFixed(1)} mm`);
/** Seconds -> "m:ss" (video timestamps, like the RODI intake sheet). */
export const clock = (t: number) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;
