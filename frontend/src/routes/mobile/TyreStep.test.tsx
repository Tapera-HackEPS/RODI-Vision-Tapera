import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { inspection, mockFetch, tyre } from "../../test/fixtures";
import { TyreStep } from "./TyreStep";

afterEach(() => vi.restoreAllMocks());
const photo = () => new File(["x"], "p.jpg", { type: "image/jpeg" });
beforeEach(() => localStorage.setItem("rodi.treadMethod", "card"));
const renderStep = (stage?: "sidewall" | "tread") =>
  render(<MemoryRouter><TyreStep inspectionId="i1" position="FL" initialStage={stage} /></MemoryRouter>);

test("retake shows Spanish reasons, Repetir foto and manual entry", async () => {
  mockFetch({
    "GET /inspections/i1": () => inspection(),
    "POST /inspections/i1/tyres/FL/tread": () => ({
      status: "retake", reasons_es: ["Foto movida: apoya el móvil y repite."], tyre: tyre("FL"), l3: null }),
  });
  renderStep("tread");
  await userEvent.upload(await screen.findByTestId("photo-input-tread"), photo());
  expect(await screen.findByText(/Foto movida/)).toBeVisible();
  expect(screen.getByRole("button", { name: "Repetir foto" })).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Introducir a mano" }));
  expect(screen.getByLabelText("Centro (mm)")).toBeVisible();
});

test("ok tread shows three depths and the light", async () => {
  const done = tyre("FL", { depth_inner: 3.4, depth_centre: 3.6, depth_outer: 3.5, min_mm: 3.4, light: "PLAN", source_depth: "auto" });
  mockFetch({
    "GET /inspections/i1": () => inspection(),
    "POST /inspections/i1/tyres/FL/tread": () => ({ status: "ok", reasons_es: [], tyre: done, l3: null }),
  });
  renderStep("tread");
  await userEvent.upload(await screen.findByTestId("photo-input-tread"), photo());
  const result = await screen.findByTestId("tread-result");
  expect(within(result).getByText("3.4 mm")).toBeVisible();
  expect(within(result).getByText("3.6 mm")).toBeVisible();
  expect(within(result).getByText("Planificar")).toBeVisible();
});

test("OCR failure opens the manual form prefilled with the raw text", async () => {
  const failed = tyre("FL", { l2: { schema_version: "1.0", level: 2, element_id: "FL", status: "failed", confidence: 0,
    warnings: [], engine: "rapid", processing_ms: 1, result: { raw_input: "2O5/55 R1G", size: null, dot: null } } });
  mockFetch({ "GET /inspections/i1": () => inspection(), "POST /inspections/i1/tyres/FL/sidewall": () => failed });
  renderStep("sidewall");
  await userEvent.upload(await screen.findByTestId("photo-input-sidewall"), photo());
  expect(await screen.findByText(/No se ha podido leer el flanco/)).toBeVisible();
  expect(screen.getByLabelText("Medida")).toHaveValue("2O5/55 R1G");
});

test("manual size error from the server is shown", async () => {
  mockFetch({
    "GET /inspections/i1": () => inspection(),
  });
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    if (init?.method === "PUT") return new Response(JSON.stringify({ detail: "No se reconoce la medida. Ejemplo: 205/55 R16 91V" }), { status: 422 });
    return new Response(JSON.stringify(inspection()));
  });
  renderStep("sidewall");
  await userEvent.click(await screen.findByRole("button", { name: "Introducir a mano" }));
  await userEvent.type(screen.getByLabelText("Medida"), "hola");
  await userEvent.click(screen.getByRole("button", { name: "Guardar" }));
  expect(await screen.findByText(/No se reconoce la medida/)).toBeVisible();
});

test("coin mode uploads one photo for the chosen zone", async () => {
  localStorage.setItem("rodi.treadMethod", "coin");
  const sent: FormData[] = [];
  const done = tyre("FL", { depth_centre: 3.6, min_mm: 3.6, light: "PLAN", source_depth: "auto" });
  mockFetch({
    "GET /inspections/i1": () => inspection(),
    "POST /inspections/i1/tyres/FL/tread": (init) => { sent.push(init!.body as FormData); return { status: "ok", reasons_es: [], tyre: done, l3: null }; },
  });
  renderStep("tread");
  await userEvent.upload(await screen.findByTestId("photo-input-coin-centre"), photo());
  expect(sent[0].get("method")).toBe("coin");
  expect(sent[0].get("zones")).toBe("centre");
  expect(await screen.findByTestId("coin-centre")).toHaveTextContent("3.6 mm");
  localStorage.clear();
});

test("coin retake reason appears on its zone", async () => {
  localStorage.setItem("rodi.treadMethod", "coin");
  mockFetch({
    "GET /inspections/i1": () => inspection(),
    "POST /inspections/i1/tyres/FL/tread": () => ({ status: "retake", reasons_es: ["No se ve la moneda de 1 €: que salga entera y con buena luz."], tyre: tyre("FL"), l3: null }),
  });
  renderStep("tread");
  await userEvent.upload(await screen.findByTestId("photo-input-coin-outer"), photo());
  expect(await screen.findByTestId("coin-outer")).toHaveTextContent("No se ve la moneda");
  localStorage.clear();
});

test("method switch is remembered", async () => {
  localStorage.clear();
  mockFetch({ "GET /inspections/i1": () => inspection() });
  renderStep("tread");
  await userEvent.click(await screen.findByRole("radio", { name: "Tarjeta" }));
  expect(localStorage.getItem("rodi.treadMethod")).toBe("card");
  expect(screen.getByTestId("photo-input-tread")).toBeInTheDocument();
});

test("each coin zone offers live camera and photo upload", async () => {
  localStorage.setItem("rodi.treadMethod", "coin");
  mockFetch({ "GET /inspections/i1": () => inspection() });
  renderStep("tread");
  const slot = await screen.findByTestId("coin-inner");
  expect(within(slot).getByRole("button", { name: /cámara en directo/i })).toBeVisible();
  expect(within(slot).getByRole("button", { name: /subir foto/i })).toBeVisible();
  await userEvent.click(within(slot).getByRole("button", { name: /cámara en directo/i }));
  expect(await screen.findByRole("dialog", { name: /interior/i })).toBeVisible();
});

test("sidewall offers live camera and photo upload", async () => {
  mockFetch({ "GET /inspections/i1": () => inspection() });
  renderStep("sidewall");
  await userEvent.click(await screen.findByRole("button", { name: /cámara en directo/i }));
  expect(await screen.findByRole("dialog", { name: /flanco/i })).toBeVisible();
  expect(screen.getByRole("button", { name: /subir foto/i })).toBeInTheDocument();
});
