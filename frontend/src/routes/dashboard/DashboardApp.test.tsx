import { act, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import type { Dashboard } from "../../api/types";
import { mockFetch } from "../../test/fixtures";
import { DashboardView } from "./DashboardApp";

afterEach(() => { vi.restoreAllMocks(); vi.useRealTimers(); });

const DATA: Dashboard = {
  date: "2026-11-28",
  kpis: { inspections: 7, tyres_replace_or_illegal: 3, tyres_plan: 2, damages: 5, pending_damages: 1 },
  inspections: [{ id: "a", plate: "6494 MGP", created_at: "2026-11-28T09:12:00Z", status: "done", worst_light: "REPLACE", damage_count: 5 }],
  leads: [{ inspection_id: "a", plate: "6494 MGP", position: "RL", min_mm: 2.1, light: "REPLACE" }],
  heatmap: { rear_bumper: 2, tailgate: 1 },
};
const VOCAB = { zones: { rear_bumper: "Paragolpes trasero", tailgate: "Portón trasero" }, groups: {}, types: {},
  severities: {}, confidences: {}, statuses: {} };

test("renders KPIs, leads, inspections and the heat-map table", async () => {
  mockFetch({ "GET /dashboard/today": () => DATA, "GET /vocab": () => VOCAB });
  render(<MemoryRouter><DashboardView /></MemoryRouter>);
  const kpi = await screen.findByRole("group", { name: "Neumáticos a sustituir" });
  expect(within(kpi).getByText("3")).toBeVisible();
  expect(screen.getByRole("group", { name: "Recepciones hoy" })).toHaveTextContent("7");
  const leads = screen.getByRole("table", { name: "Neumáticos a cambiar o planificar" });
  expect(within(leads).getByText("Trasera izquierda")).toBeVisible();
  expect(within(leads).getByText("Sustituir")).toBeVisible();
  expect(screen.getByRole("link", { name: "Informe de 6494 MGP" })).toHaveAttribute("href", "/api/inspections/a/report");
  const zones = screen.getByRole("table", { name: "Zonas con más daños" });
  expect(within(zones).getAllByRole("row")[1]).toHaveTextContent("Paragolpes trasero2");
  expect(screen.getByTestId("zone-rear_bumper")).toHaveAttribute("data-heat", "2");
});

test("polls every 10 seconds", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const f = mockFetch({ "GET /dashboard/today": () => DATA, "GET /vocab": () => VOCAB });
  render(<MemoryRouter><DashboardView /></MemoryRouter>);
  await screen.findByRole("group", { name: "Recepciones hoy" });
  const calls = () => f.mock.calls.filter(([u]) => String(u).includes("/dashboard")).length;
  const before = calls();
  await act(async () => { await vi.advanceTimersByTimeAsync(10_000); });
  expect(calls()).toBe(before + 1);
});

test("empty day invites to start a reception", async () => {
  mockFetch({ "GET /dashboard/today": () => ({ ...DATA, kpis: { ...DATA.kpis, inspections: 0 }, inspections: [], leads: [], heatmap: {} }),
    "GET /vocab": () => VOCAB });
  render(<MemoryRouter><DashboardView /></MemoryRouter>);
  expect(await screen.findByText(/Aún no hay recepciones hoy/)).toBeVisible();
});
