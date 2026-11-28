import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { inspection, mockFetch, tyre } from "../../test/fixtures";
import { InspectionHub } from "./InspectionHub";

afterEach(() => vi.restoreAllMocks());

test("hub shows the four tyres with their state", async () => {
  const i = inspection();
  i.tyres[2] = tyre("RL", { light: "REPLACE", min_mm: 2.1, size_normalized: "205/55 R16 91V" });
  mockFetch({ "GET /inspections/i1": () => i });
  render(<MemoryRouter><InspectionHub inspectionId="i1" /></MemoryRouter>);
  expect(await screen.findByRole("link", { name: /Trasera izquierda.*Sustituir/ })).toBeVisible();
  expect(screen.getByRole("link", { name: /Delantera derecha.*Sin empezar/ })).toBeVisible();
  expect(screen.getByRole("link", { name: /Daños/ })).toBeVisible();
});
