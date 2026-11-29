// Hand-written from docs/contract/l2.json, l3.json and api/app/schemas.py.
export type Position = "FL" | "FR" | "RL" | "RR";
export type Zone3 = "inner" | "centre" | "outer";
export type Light = "ILLEGAL" | "REPLACE" | "PLAN" | "OK";
export type Orientation = "inner_left" | "inner_right";

export interface Envelope<T> {
  schema_version: "1.0"; level: number; element_id: string;
  status: "ok" | "partial" | "failed"; result: T | null; confidence: number;
  warnings: string[]; engine: string; processing_ms: number;
}
export interface SizeInfo {
  width_mm: number | null; aspect_ratio_pct: number | null; rim_diameter_in: number | null;
  load_index: number | null; load_kg: number | null; speed_rating: string | null; speed_kmh: number | null;
  normalized: string | null;
}
export interface L2Result { raw_input: string; size: SizeInfo | null; dot: { date_code: string | null; age_years: number | null } | null }
export interface L3Result {
  depth_mm: Record<Zone3, number | null>; min_mm: number | null; traffic_light: Light | null;
  borrowed_zones: Zone3[]; per_zone_confidence: Partial<Record<Zone3, number>>;
}
export interface Tyre {
  position: Position; size_normalized: string | null; size: SizeInfo | null; dot_code: string | null;
  age_years: number | null; depth_inner: number | null; depth_centre: number | null; depth_outer: number | null;
  borrowed_zones: Zone3[]; source_size: "auto" | "manual" | null; source_depth: "auto" | "manual" | null;
  min_mm: number | null; light: Light | null; l2: Envelope<L2Result> | null; l3: Envelope<L3Result> | null;
}
export interface Damage {
  id: string; zone: string; location_note: string | null; type: string; severity: string;
  confidence: "alta" | "media" | "baja" | null; status: "confirmed" | "pending"; source: "ai" | "manual";
  description: string | null; video_t0: number | null; video_t1: number | null;
  overview_media_id: string | null; zoom_media_id: string | null;
}
export interface Vehicle {
  plate: string | null; make_model: string | null; colour: string | null; km: number | null;
  order_no: string | null; customer: string | null; centre: string | null;
}
export interface Inspection extends Vehicle {
  id: string; phase: "checkin" | "checkout"; parent_id: string | null; created_at: string;
  status: "open" | "done"; tyres: Tyre[]; damages: Damage[];
  video_ai?: VideoAI | null; video_ai_note?: string | null;  // AI pass over the 360° video (background)
}
export interface TreadOut { status: "ok" | "retake"; l3: Envelope<L3Result>; reasons_es: string[]; tyre: Tyre }
export interface Vocab {
  zones: Record<string, string>; groups: Record<string, string[]>; types: Record<string, string>;
  severities: Record<string, string>; confidences: Record<string, string>; statuses: Record<string, string>;
}
export interface TyrePut {
  size_text?: string; dot_text?: string; depth_inner?: number | null; depth_centre?: number | null; depth_outer?: number | null;
}
export interface DamageIn {
  zone: string; type: string; severity?: string; status?: "confirmed" | "pending";
  confidence?: string | null; location_note?: string | null; description?: string | null;
  frame_id?: string; point?: [number, number];
}
export interface Frame { media_id: string; t: number }
export type VideoAI = "running" | "on" | "off" | "error";
export interface VideoOut { frames: Frame[]; damages: Damage[]; ai: VideoAI; warnings: string[] }
export interface Dashboard {
  date: string;
  kpis: { inspections: number; tyres_replace_or_illegal: number; tyres_plan: number; damages: number; pending_damages: number };
  inspections: { id: string; plate: string | null; created_at: string; status: string; worst_light: Light | null; damage_count: number }[];
  leads: { inspection_id: string; plate: string | null; position: Position; min_mm: number | null; light: Light }[];
  heatmap: Record<string, number>;
}
