import type { Inspection, Tyre } from "../api/types";

export function tyre(position: Tyre["position"], over: Partial<Tyre> = {}): Tyre {
  return {
    position, size_normalized: null, size: null, dot_code: null, age_years: null,
    depth_inner: null, depth_centre: null, depth_outer: null, borrowed_zones: [],
    source_size: null, source_depth: null, min_mm: null, light: null, l2: null, l3: null, ...over,
  };
}

export function inspection(over: Partial<Inspection> = {}): Inspection {
  return {
    id: "i1", plate: "1234ABC", phase: "checkin", parent_id: null, created_at: "2026-11-28T10:00:00Z",
    status: "open", make_model: null, colour: null, km: null, order_no: null, customer: null, centre: null,
    tyres: (["FL", "FR", "RL", "RR"] as const).map((p) => tyre(p)), damages: [], ...over,
  };
}

type Handler = (init?: RequestInit) => unknown;
/** Route fetch by "METHOD /path" (prefix match after /api). Unmatched → 404. */
export function mockFetch(routes: Record<string, Handler>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input).replace(/^\/api/, "");
    const key = `${init?.method ?? "GET"} ${url}`;
    const match = Object.keys(routes).find((k) => key === k || key.startsWith(k + "?"));
    if (!match) return new Response(JSON.stringify({ detail: "no mock " + key }), { status: 404 });
    return new Response(JSON.stringify(routes[match](init)), { status: 200 });
  });
}
