import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { CarDiagram } from "./CarDiagram";

test("tapping a zone calls onZoneTap with its id", async () => {
  const f = vi.fn();
  render(<CarDiagram highlights={{}} onZoneTap={f} labels={{ front_bumper: "Paragolpes delantero" }} />);
  const zone = screen.getByTestId("zone-front_bumper");
  expect(zone).toHaveAttribute("aria-label", "Paragolpes delantero");
  await userEvent.click(zone);
  expect(f).toHaveBeenCalledWith("front_bumper");
});

test("confirmed zone gets its class", () => {
  render(<CarDiagram highlights={{ rear_right_door: "confirmed", hood: "suggested" }} />);
  expect(screen.getByTestId("zone-rear_right_door")).toHaveClass("confirmed");
  expect(screen.getByTestId("zone-hood")).toHaveClass("suggested");
  expect(screen.getByTestId("zone-roof")).not.toHaveAttribute("role");
});

test("counts paint a heat level", () => {
  render(<CarDiagram highlights={{}} counts={{ hood: 4, roof: 1 }} />);
  expect(screen.getByTestId("zone-hood")).toHaveAttribute("data-heat", "4");
  expect(screen.getByTestId("zone-roof")).toHaveAttribute("data-heat", "1");
});
