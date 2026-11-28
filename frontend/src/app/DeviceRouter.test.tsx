import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { DeviceRouter } from "./DeviceRouter";

beforeEach(() => localStorage.clear());

test("query param persists choice and routes", async () => {
  render(<MemoryRouter initialEntries={["/?view=mobile"]}><DeviceRouter mobile={<p>movil</p>} dashboard={<p>panel</p>} /></MemoryRouter>);
  expect(localStorage.getItem("rodi.view")).toBe("mobile");
  expect(await screen.findByText("movil")).toBeInTheDocument();
});

test("stored choice wins over auto", async () => {
  localStorage.setItem("rodi.view", "dashboard");
  render(<MemoryRouter initialEntries={["/"]}><DeviceRouter mobile={<p>movil</p>} dashboard={<p>panel</p>} /></MemoryRouter>);
  expect(await screen.findByText("panel")).toBeInTheDocument();
});
