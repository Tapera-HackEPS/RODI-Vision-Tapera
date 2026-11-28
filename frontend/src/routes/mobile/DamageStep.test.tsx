import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import type { Damage } from "../../api/types";
import { inspection, mockFetch } from "../../test/fixtures";
import { DamageStep } from "./DamageStep";

afterEach(() => vi.restoreAllMocks());
const VOCAB = {
  zones: { front_bumper: "Paragolpes delantero", hood: "Capó" }, groups: {},
  types: { scratch: "Rayada", dent: "Abolladura" }, severities: { minor: "Leve", unknown: "Sin valorar" },
  confidences: { media: "Media" }, statuses: { confirmed: "Confirmado", pending: "Pendiente de verificar" },
};
const dmg = (over: Partial<Damage>): Damage => ({
  id: "d1", zone: "hood", location_note: null, type: "dent", severity: "unknown", confidence: null,
  status: "confirmed", source: "manual", description: null, video_t0: null, video_t1: null,
  overview_media_id: null, zoom_media_id: null, ...over,
});

test("tap a zone, pick a type and save a damage", async () => {
  const added: unknown[] = [];
  mockFetch({
    "GET /vocab": () => VOCAB,
    "GET /inspections/i1": () => inspection(),
    "POST /inspections/i1/damages": (init) => { added.push(JSON.parse(String(init!.body))); return dmg({ zone: "front_bumper" }); },
  });
  render(<MemoryRouter><DamageStep inspectionId="i1" /></MemoryRouter>);
  await userEvent.click(await screen.findByTestId("zone-front_bumper"));
  expect(screen.getByRole("dialog", { name: "Paragolpes delantero" })).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Rayada" }));
  await userEvent.type(screen.getByLabelText(/Dónde exactamente/), "esquina izquierda");
  await userEvent.click(screen.getByRole("button", { name: "Guardar daño" }));
  expect(added[0]).toMatchObject({ zone: "front_bumper", type: "scratch", location_note: "esquina izquierda" });
});

test("pending AI damage is labelled and can be confirmed", async () => {
  const patched: unknown[] = [];
  mockFetch({
    "GET /vocab": () => VOCAB,
    "GET /inspections/i1": () => inspection({ damages: [dmg({ status: "pending", source: "ai" })] }),
    "PATCH /damages/d1": (init) => { patched.push(JSON.parse(String(init!.body))); return dmg({ status: "confirmed" }); },
  });
  render(<MemoryRouter><DamageStep inspectionId="i1" /></MemoryRouter>);
  expect(await screen.findByText("Sugerencia de IA — pendiente de confirmación")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Confirmar" }));
  expect(patched[0]).toEqual({ status: "confirmed" });
});

test("video upload is shown but not available yet", async () => {
  mockFetch({ "GET /vocab": () => VOCAB, "GET /inspections/i1": () => inspection() });
  render(<MemoryRouter><DamageStep inspectionId="i1" /></MemoryRouter>);
  expect(await screen.findByRole("button", { name: /Subir vídeo 360/ })).toBeDisabled();
});

test("a failed photo keeps the damage and does not duplicate it", async () => {
  let adds = 0;
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const u = String(input);
    if (u.endsWith("/vocab")) return new Response(JSON.stringify(VOCAB));
    if (u.endsWith("/photo")) return new Response(JSON.stringify({ detail: "La foto supera 15 MB" }), { status: 413 });
    if (init?.method === "POST") { adds++; return new Response(JSON.stringify(dmg({ zone: "hood" }))); }
    return new Response(JSON.stringify(inspection()));
  });
  render(<MemoryRouter><DamageStep inspectionId="i1" /></MemoryRouter>);
  await userEvent.click(await screen.findByTestId("zone-hood"));
  await userEvent.click(screen.getByRole("button", { name: "Abolladura" }));
  await userEvent.upload(screen.getByTestId("photo-input-damage"), new File(["x"], "d.jpg", { type: "image/jpeg" }));
  await userEvent.click(screen.getByRole("button", { name: "Guardar daño" }));
  expect(await screen.findByText(/Daño guardado, pero la foto no se ha subido/)).toBeVisible();
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(adds).toBe(1);
});

test("a zone can be picked from a list instead of the diagram", async () => {
  mockFetch({ "GET /vocab": () => ({ ...VOCAB, groups: { frontal: ["front_bumper"], "capó": ["hood"] } }),
    "GET /inspections/i1": () => inspection() });
  render(<MemoryRouter><DamageStep inspectionId="i1" /></MemoryRouter>);
  await userEvent.selectOptions(await screen.findByLabelText("O elige la zona en una lista"), "hood");
  expect(screen.getByRole("dialog", { name: "Capó" })).toBeVisible();
});
