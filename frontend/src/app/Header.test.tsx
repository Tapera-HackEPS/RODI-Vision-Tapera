import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { Header } from "./Header";

test("toggle switches to the dashboard and remembers it", async () => {
  localStorage.clear();
  render(<MemoryRouter initialEntries={["/m"]}><Routes>
    <Route path="/m" element={<Header view="mobile" />} />
    <Route path="/d" element={<p>panel</p>} />
  </Routes></MemoryRouter>);
  await userEvent.click(screen.getByRole("button", { name: "Ver panel" }));
  expect(localStorage.getItem("rodi.view")).toBe("dashboard");
  expect(screen.getByText("panel")).toBeInTheDocument();
});

test("mobile header links to the guide", () => {
  render(<MemoryRouter><Header view="mobile" /></MemoryRouter>);
  expect(screen.getByRole("link", { name: "Ayuda" })).toHaveAttribute("href", "/m/guia");
});
