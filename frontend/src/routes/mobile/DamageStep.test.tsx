import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import type { Damage, VideoAI } from "../../api/types";
import { inspection, mockFetch } from "../../test/fixtures";
import { DamageStep, VIDEO_POLL } from "./DamageStep";

afterEach(() => vi.restoreAllMocks());
beforeEach(() => { VIDEO_POLL.ms = 20; });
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

const FRAMES = [{ media_id: "f0", t: 0 }, { media_id: "f1", t: 12.4 }, { media_id: "f2", t: 25 }];
const video = () => new File(["v"], "walk.mp4", { type: "video/mp4" });

test("the 360 video gives frames at once; the AI result arrives later on its own", async () => {
  const sent: FormData[] = [];
  let state: VideoAI | null = null;
  let gets = 0;
  mockFetch({
    "GET /vocab": () => VOCAB,
    "GET /inspections/i1/frames": () => [],
    "GET /inspections/i1": () => {
      if (state === "running" && ++gets > 2) state = "on";  // the background pass finishes
      return state === "on"
        ? inspection({ video_ai: "on", damages: [dmg({ status: "pending", source: "ai" })] })
        : inspection({ video_ai: state });
    },
    "POST /inspections/i1/video": (init) => { sent.push(init!.body as FormData); state = "running"; return { frames: FRAMES, damages: [], ai: "running", warnings: [] }; },
  });
  render(<MemoryRouter><DamageStep inspectionId="i1" /></MemoryRouter>);
  await userEvent.upload(await screen.findByTestId("photo-input-video-record"), video());
  expect(sent[0].get("file")).toBeInstanceOf(File);
  expect(await screen.findByRole("button", { name: "Fotograma 0:12" })).toBeVisible();
  expect(screen.getByText(/La IA está revisando el vídeo/)).toBeVisible();
  expect(await screen.findByText(/1 posible daño/)).toBeVisible();
  expect(screen.queryByText(/La IA está revisando el vídeo/)).toBeNull();
});

test("without AI it asks to tap the frames", async () => {
  mockFetch({
    "GET /vocab": () => VOCAB,
    "GET /inspections/i1/frames": () => [],
    "GET /inspections/i1": () => inspection({ video_ai: "off" }),
    "POST /inspections/i1/video": () => ({ frames: FRAMES, damages: [], ai: "running", warnings: [] }),
  });
  render(<MemoryRouter><DamageStep inspectionId="i1" /></MemoryRouter>);
  await userEvent.upload(await screen.findByTestId("photo-input-video-upload"), video());
  expect(await screen.findByText(/toca un fotograma/i)).toBeVisible();
});

test("tag a damage on a video frame: tap the spot, pick the zone, save", async () => {
  const added: Record<string, unknown>[] = [];
  mockFetch({
    "GET /vocab": () => ({ ...VOCAB, groups: { frontal: ["front_bumper"], capó: ["hood"] } }),
    "GET /inspections/i1/frames": () => FRAMES,
    "GET /inspections/i1": () => inspection(),
    "POST /inspections/i1/damages": (init) => { added.push(JSON.parse(String(init!.body))); return dmg({}); },
  });
  render(<MemoryRouter><DamageStep inspectionId="i1" /></MemoryRouter>);
  await userEvent.click(await screen.findByRole("button", { name: "Fotograma 0:12" }));
  const img = screen.getByAltText("Fotograma 0:12");
  vi.spyOn(img, "getBoundingClientRect").mockReturnValue({ left: 0, top: 0, width: 200, height: 400, right: 200, bottom: 400, x: 0, y: 0, toJSON: () => ({}) });
  await userEvent.pointer({ keys: "[MouseLeft]", target: img, coords: { clientX: 50, clientY: 100 } });
  await userEvent.selectOptions(screen.getByLabelText("Zona del daño"), "hood");
  await userEvent.click(screen.getByRole("button", { name: "Abolladura" }));
  await userEvent.click(screen.getByRole("button", { name: "Guardar daño" }));
  expect(added[0]).toMatchObject({ zone: "hood", type: "dent", frame_id: "f1", point: [0.25, 0.25] });
});

test("a damage from the video shows when it is seen", async () => {
  mockFetch({
    "GET /vocab": () => VOCAB,
    "GET /inspections/i1/frames": () => FRAMES,
    "GET /inspections/i1": () => inspection({ damages: [dmg({ video_t0: 21, video_t1: 26, zoom_media_id: "z1", description: "Golpe bajo el piloto" })] }),
  });
  render(<MemoryRouter><DamageStep inspectionId="i1" /></MemoryRouter>);
  expect(await screen.findByText(/Se ve en 0:21–0:26/)).toBeVisible();
  expect(screen.getByText("Golpe bajo el piloto")).toBeVisible();
  expect(screen.getByRole("img", { name: /Capó/ })).toHaveAttribute("src", "/api/media/z1");
});

test("an AI failure says so instead of 'no damages'", async () => {
  mockFetch({
    "GET /vocab": () => VOCAB,
    "GET /inspections/i1/frames": () => [],
    "GET /inspections/i1": () => inspection({ video_ai: "error", video_ai_note: "frames 0-2: GEMINI_API_KEY not set" }),
    "POST /inspections/i1/video": () => ({ frames: FRAMES, damages: [], ai: "running", warnings: [] }),
  });
  render(<MemoryRouter><DamageStep inspectionId="i1" /></MemoryRouter>);
  await userEvent.upload(await screen.findByTestId("photo-input-video-upload"), video());
  expect(await screen.findByText(/no ha podido analizar el vídeo/i)).toBeVisible();
  expect(screen.getByText(/GEMINI_API_KEY not set/)).toBeVisible();
  expect(screen.queryByText(/no ha visto daños/i)).toBeNull();
});

test("an AI suggestion shows its confidence", async () => {
  mockFetch({
    "GET /vocab": () => VOCAB,
    "GET /inspections/i1/frames": () => [],
    "GET /inspections/i1": () => inspection({ damages: [dmg({ status: "pending", source: "ai", confidence: "media" })] }),
  });
  render(<MemoryRouter><DamageStep inspectionId="i1" /></MemoryRouter>);
  expect(await screen.findByText(/Seguridad: Media/)).toBeVisible();
});
