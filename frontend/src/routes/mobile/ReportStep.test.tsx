import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { inspection, mockFetch } from "../../test/fixtures";
import { ReportStep } from "./ReportStep";

afterEach(() => vi.restoreAllMocks());

test("share uses the native sheet with the report link", async () => {
  mockFetch({ "GET /inspections/i1": () => inspection() });
  const share = vi.fn().mockResolvedValue(undefined);
  Object.assign(navigator, { share });
  render(<MemoryRouter><ReportStep inspectionId="i1" /></MemoryRouter>);
  await userEvent.click(await screen.findByRole("button", { name: "Compartir" }));
  expect(share).toHaveBeenCalledWith(expect.objectContaining({ url: `${location.origin}/api/inspections/i1/report` }));
});

test("vehicle details are saved", async () => {
  const sent: unknown[] = [];
  mockFetch({
    "GET /inspections/i1": () => inspection(),
    "PATCH /inspections/i1": (init) => { sent.push(JSON.parse(String(init!.body))); return inspection({ make_model: "Seat Ibiza" }); },
  });
  render(<MemoryRouter><ReportStep inspectionId="i1" /></MemoryRouter>);
  await userEvent.type(await screen.findByLabelText("Vehículo"), "Seat Ibiza");
  await userEvent.click(screen.getByRole("button", { name: "Guardar datos" }));
  expect(sent[0]).toMatchObject({ make_model: "Seat Ibiza" });
  expect(await screen.findByText("Datos guardados")).toBeVisible();
});
