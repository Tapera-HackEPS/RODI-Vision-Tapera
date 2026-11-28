import type {
  Damage, DamageIn, Dashboard, Inspection, Orientation, Position, TreadOut, Tyre, TyrePut, Vehicle, Vocab, Zone3,
} from "./types";

const BASE = "/api";
const TIMEOUT_MS = 90_000; // CPU OCR on a VPS is slow; longer than this is a dead connection

const PYDANTIC_ES: Record<string, string> = {
  less_than_equal: "El valor es demasiado alto",
  less_than: "El valor es demasiado alto",
  greater_than_equal: "El valor no puede ser negativo",
  greater_than: "El valor es demasiado bajo",
  string_too_long: "El texto es demasiado largo",
  missing: "Falta un dato obligatorio",
  literal_error: "Opción no válida",
  int_parsing: "Escribe solo números",
  float_parsing: "Escribe un número",
};

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

function detailMessage(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => {
      const msg = String(d?.msg ?? d);
      if (msg.startsWith("Value error, ")) return msg.slice(13); // our own Spanish validators
      return PYDANTIC_ES[d?.type] ?? "Dato no válido";
    }).join(". ");
  }
  return "Error inesperado del servidor.";
}

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  let r: Response;
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), TIMEOUT_MS);
  try {
    r = await fetch(BASE + path, { ...init, signal: ctl.signal });
  } catch {
    throw new ApiError(0, ctl.signal.aborted
      ? "La conexión ha tardado demasiado: revisa la red y repite."
      : "Sin conexión con el servidor: revisa la red y vuelve a intentarlo.");
  } finally {
    clearTimeout(timer);
  }
  if (r.status === 204) return undefined as T;
  const body = await r.json().catch(() => ({}));
  if (!r.ok) {
    const detail = (body as { detail?: unknown }).detail;
    if (detail === undefined && r.status === 413) throw new ApiError(413, "La foto es demasiado grande: haz otra con menos resolución.");
    if (detail === undefined && r.status >= 500) throw new ApiError(r.status, "El servidor no responde ahora mismo: espera un momento y repite.");
    throw new ApiError(r.status, detailMessage(detail));
  }
  return body as T;
}

const json = (method: string, data: unknown): RequestInit => ({
  method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(data),
});

function files(list: File[], extra: Record<string, string | undefined> = {}, field = "files"): RequestInit {
  const fd = new FormData();
  list.forEach((f) => fd.append(field, f));
  Object.entries(extra).forEach(([k, v]) => v !== undefined && fd.append(k, v));
  return { method: "POST", body: fd };
}

export const api = {
  createInspection: (plate: string | null) => req<Inspection>("/inspections", json("POST", { plate })),
  listInspections: () => req<Inspection[]>("/inspections"),
  getInspection: (id: string) => req<Inspection>(`/inspections/${id}`),
  patchInspection: (id: string, v: Partial<Vehicle> & { status?: "open" | "done" }) =>
    req<Inspection>(`/inspections/${id}`, json("PATCH", v)),
  uploadSidewall: (id: string, pos: Position, f: File[]) => req<Tyre>(`/inspections/${id}/tyres/${pos}/sidewall`, files(f)),
  putTyre: (id: string, pos: Position, body: TyrePut) => req<Tyre>(`/inspections/${id}/tyres/${pos}`, json("PUT", body)),
  uploadTread: (id: string, pos: Position, f: File[],
    opts: { orientation?: Orientation; method?: "card" | "coin"; zones?: Zone3[] } = {}) =>
    req<TreadOut>(`/inspections/${id}/tyres/${pos}/tread`,
      files(f, { orientation: opts.orientation, method: opts.method, zones: opts.zones?.join(",") })),
  addDamage: (id: string, d: DamageIn) => req<Damage>(`/inspections/${id}/damages`, json("POST", d)),
  patchDamage: (damageId: string, d: Partial<DamageIn>) => req<Damage>(`/damages/${damageId}`, json("PATCH", d)),
  deleteDamage: (damageId: string) => req<void>(`/damages/${damageId}`, { method: "DELETE" }),
  damagePhoto: (damageId: string, f: File) => req<Damage>(`/damages/${damageId}/photo`, files([f], {}, "file")),
  vocab: () => req<Vocab>("/vocab"),
  dashboard: (date?: string) => req<Dashboard>(`/dashboard/today${date ? `?date=${date}` : ""}`),
  reportUrl: (id: string) => `${BASE}/inspections/${id}/report`,
  intakeUrl: (id: string) => `${BASE}/inspections/${id}/intake`,
  mediaUrl: (mediaId: string) => `${BASE}/media/${mediaId}`,
};
