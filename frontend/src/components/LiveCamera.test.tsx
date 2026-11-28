import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { guideCrop, sidewallCrop } from "./guideCrop";
import { LiveCamera } from "./LiveCamera";

test("guide crop maps the on-screen circle to video pixels (object-fit: cover)", () => {
  // Portrait phone: 1080x1920 stream shown on a 390x844 screen, guide 45% of the width.
  const c = guideCrop(1080, 1920, 390, 844, 0.45);
  const scale = Math.max(390 / 1080, 844 / 1920);
  const d = (0.45 * 390) / scale;
  expect(c.guideDiameter).toBeCloseTo(d, 3);
  expect(c.side).toBeCloseTo(2.2 * d, 3);
  expect(c.sx).toBeCloseTo((1080 - c.side) / 2, 3);
  expect(c.sy).toBeCloseTo((1920 - c.side) / 2, 3);
});

test("guide crop never leaves the frame", () => {
  const c = guideCrop(640, 480, 1000, 400, 0.9);
  expect(c.side).toBeLessThanOrEqual(480);
  expect(c.sx).toBeGreaterThanOrEqual(0);
  expect(c.sy).toBeGreaterThanOrEqual(0);
});

test("without camera access it explains why and closes", async () => {
  const onClose = vi.fn();
  render(<LiveCamera title="Centro" onCapture={() => {}} onClose={onClose} />);
  expect(await screen.findByText(/no puede abrir la cámara en directo/i)).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Cerrar" }));
  expect(onClose).toHaveBeenCalled();
});

test("sidewall crop keeps the guide band plus a margin, centred", () => {
  // Portrait 1080x1920 on 390x844: band 85% x 28% of the short side, 1.3x margin.
  const c = sidewallCrop(1080, 1920, 390, 844);
  const scale = Math.max(390 / 1080, 844 / 1920);
  expect(c.w).toBeCloseTo(Math.min(1080, (1.3 * 0.85 * 390) / scale), 3);
  expect(c.h).toBeCloseTo((1.3 * 0.28 * 390) / scale, 3);
  expect(c.sx).toBeCloseTo((1080 - c.w) / 2, 3);
  expect(c.sy).toBeCloseTo((1920 - c.h) / 2, 3);
});
