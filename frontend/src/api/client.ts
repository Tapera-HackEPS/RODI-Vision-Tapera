import type {
  Damage, DamageIn, Dashboard, Frame, Inspection, Orientation, Position, TreadOut, Tyre, TyrePut, Vehicle, VideoOut, Vocab, Zone3,
} from "./types";

const BASE = "/api";
const TIMEOUT_MS = 90_000; // CPU OCR on a VPS is slow; longer than this is a dead connection
const VIDEO_TIMEOUT_MS = 15 * 60_000; // uploading a 1-minute phone video on venue Wi-Fi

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

type TokenGetter = () => Promise<string>;
let tokenGetter: TokenGetter | null = null;
/** Set by AuthGate when Auth0 is on: every request then carries the access token. */
export function setTokenGetter(fn: TokenGetter | null) { tokenGetter = fn; }

async function authHeaders(init: RequestInit): Promise<RequestInit> {
  if (!tokenGetter) return init;
  const headers = new Headers(init.headers);
  headers.set("Authorization", `Bearer ${await tokenGetter()}`);
  return { ...init, headers };
}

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

async function req<T>(path: string, init: RequestInit = {}, timeoutMs = TIMEOUT_MS): Promise<T> {
  let r: Response;
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    r = await fetch(BASE + path, { ...(await authHeaders(init)), signal: ctl.signal });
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
    if (r.status === 401) throw new ApiError(401, "Tu sesión ha caducado: vuelve a entrar.");
    if (detail === undefined && r.status === 413) throw new ApiError(413, "El archivo es demasiado grande: hazlo con menos resolución o más corto.");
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

/** The workshop sheet is staff-only: with Auth0 it is fetched with the token and written into a new window. */
async function openIntake(id: string) {
  const w = window.open("", "_blank"); // synchronously, inside the click: popup blockers allow it
  if (!w) throw new ApiError(0, "El navegador ha bloqueado la ventana: permite ventanas emergentes.");
  w.document.open();
  w.document.write("<p style='font-family:sans-serif'>Cargando la hoja de taller…</p>");
  const r = await fetch(`${BASE}/inspections/${id}/intake`, await authHeaders({}));
  const html = await r.text();
  w.document.open(); // about:blank keeps this page's base URL, so /api/media images resolve
  w.document.write(r.ok ? html : "<p style='font-family:sans-serif'>No se ha podido abrir la hoja de taller. Vuelve a entrar.</p>");
  w.document.close();
}

export const hasToken = () => tokenGetter !== null;

export const api = {
  openIntake,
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
  uploadVideo: (id: string, f: File) => req<VideoOut>(`/inspections/${id}/video`, files([f], {}, "file"), VIDEO_TIMEOUT_MS),
  frames: (id: string) => req<Frame[]>(`/inspections/${id}/frames`),
  vocab: () => req<Vocab>("/vocab"),
  dashboard: (date?: string) => req<Dashboard>(`/dashboard/today${date ? `?date=${date}` : ""}`),
  reportUrl: (id: string) => `${BASE}/inspections/${id}/report`,
  intakeUrl: (id: string) => `${BASE}/inspections/${id}/intake`,
  mediaUrl: (mediaId: string) => `${BASE}/media/${mediaId}`,
};
