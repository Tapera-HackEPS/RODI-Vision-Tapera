import type {
  Damage, DamageIn, Dashboard, Inspection, Orientation, Position, TreadOut, Tyre, TyrePut, Vehicle, Vocab,
} from "./types";

const BASE = "/api";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

function detailMessage(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d) => String(d?.msg ?? d).replace(/^Value error, /, "")).join(". ");
  return "Error inesperado del servidor.";
}

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  let r: Response;
  try {
    r = await fetch(BASE + path, init);
  } catch {
    throw new ApiError(0, "Sin conexión con el servidor: revisa la red y vuelve a intentarlo.");
  }
  if (r.status === 204) return undefined as T;
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new ApiError(r.status, detailMessage((body as { detail?: unknown }).detail));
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
  uploadTread: (id: string, pos: Position, f: File[], orientation?: Orientation) =>
    req<TreadOut>(`/inspections/${id}/tyres/${pos}/tread`, files(f, { orientation })),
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
