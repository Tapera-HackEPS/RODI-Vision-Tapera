import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { mockFetch } from "../../test/fixtures";
import { Guide } from "./Guide";
import { HowItWorks } from "./Start";

afterEach(() => { vi.restoreAllMocks(); localStorage.clear(); });

test("guide covers every step of the intake", () => {
  render(<MemoryRouter><Guide /></MemoryRouter>);
  for (const h of ["Antes de empezar", "1. Neumáticos: flanco", "2. Neumáticos: dibujo", "3. Daños de carrocería", "4. Informe para el cliente", "Panel del taller (PC)"]) {
    expect(screen.getByRole("heading", { name: h })).toBeVisible();
  }
});

test("how-it-works card can be hidden and stays hidden", async () => {
  mockFetch({ "GET /inspections": () => [] });
  const { unmount } = render(<MemoryRouter><HowItWorks /></MemoryRouter>);
  expect(screen.getByRole("heading", { name: "Cómo funciona" })).toBeVisible();
  expect(screen.getByRole("link", { name: "Ver la guía completa" })).toHaveAttribute("href", "/m/guia");
  await userEvent.click(screen.getByRole("button", { name: "Ocultar" }));
  expect(screen.queryByRole("heading", { name: "Cómo funciona" })).toBeNull();
  unmount();
  render(<MemoryRouter><HowItWorks /></MemoryRouter>);
  expect(screen.queryByRole("heading", { name: "Cómo funciona" })).toBeNull();
  expect(screen.getByRole("link", { name: "Cómo funciona" })).toBeVisible();
});
