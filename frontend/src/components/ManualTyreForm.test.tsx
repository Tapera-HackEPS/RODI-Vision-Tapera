import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { tyre } from "../test/fixtures";
import { ManualTyreForm } from "./ManualTyreForm";

afterEach(() => vi.restoreAllMocks());

function setup(t = tyre("FL")) {
  const sent: unknown[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (_u, init) => {
    sent.push(JSON.parse(String(init!.body)));
    return new Response(JSON.stringify(t));
  });
  render(<ManualTyreForm inspectionId="i1" tyre={t} mode="tread" onSaved={() => {}} />);
  return sent;
}

test("only changed zones are sent, so an estimated zone stays estimated", async () => {
  const sent = setup(tyre("FL", { depth_inner: 5, depth_centre: 6, depth_outer: 5.5, borrowed_zones: ["centre"] }));
  const inner = screen.getByLabelText("Interior (mm)");
  await userEvent.clear(inner); await userEvent.type(inner, "4.2");
  await userEvent.click(screen.getByRole("button", { name: "Guardar" }));
  expect(sent[0]).toEqual({ depth_inner: 4.2 });
});

test("a decimal comma is accepted", async () => {
  const sent = setup();
  await userEvent.type(screen.getByLabelText("Centro (mm)"), "2,6");
  await userEvent.click(screen.getByRole("button", { name: "Guardar" }));
  expect(sent[0]).toEqual({ depth_centre: 2.6 });
});

test("out-of-range depth is refused in Spanish without calling the server", async () => {
  const sent = setup();
  await userEvent.type(screen.getByLabelText("Centro (mm)"), "55");
  await userEvent.click(screen.getByRole("button", { name: "Guardar" }));
  expect(screen.getByRole("alert")).toHaveTextContent("entre 0 y 20 mm");
  expect(sent).toHaveLength(0);
});
