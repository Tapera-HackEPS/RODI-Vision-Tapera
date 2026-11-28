import type { Light } from "../api/types";
import { LIGHT_ES } from "../app/labels";

export function TrafficLight({ light }: { light: Light | null }) {
  return light ? <span className={`light ${light}`}>{LIGHT_ES[light]}</span> : <span className="light none">Sin datos</span>;
}
