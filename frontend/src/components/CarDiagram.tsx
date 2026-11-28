import { useEffect, useRef } from "react";
// Same file the HTML report paints, so app and report never drift.
import svgRaw from "../../../core/rodi_core/report/templates/car_diagram.svg?raw";

export type Highlight = "confirmed" | "suggested";

export function CarDiagram({ highlights, counts, onZoneTap, labels = {}, selected }: {
  highlights: Record<string, Highlight>;
  counts?: Record<string, number>;
  onZoneTap?: (zone: string) => void;
  labels?: Record<string, string>;
  selected?: string | null;
}) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const max = Math.max(1, ...Object.values(counts ?? {}));
    ref.current?.querySelectorAll<SVGElement>(".zones > [id]").forEach((el) => {
      const z = el.id;
      el.dataset.testid = `zone-${z}`;
      el.classList.toggle("confirmed", highlights[z] === "confirmed");
      el.classList.toggle("suggested", highlights[z] === "suggested");
      el.classList.toggle("selected", selected === z);
      const n = counts?.[z] ?? 0;
      if (counts) {
        el.dataset.heat = String(n);
        el.style.fill = n ? `rgba(200, 16, 46, ${(0.18 + 0.82 * (n / max)).toFixed(2)})` : "";
      }
      if (onZoneTap) {
        el.setAttribute("role", "button");
        el.setAttribute("tabindex", "0");
        el.setAttribute("aria-label", labels[z] ?? z);
      } else {
        el.removeAttribute("role");
        el.removeAttribute("tabindex");
        el.setAttribute("aria-label", n ? `${labels[z] ?? z}: ${n}` : labels[z] ?? z);
      }
      // Native hover tooltip with the zone name (and count on the heat-map).
      const tip = el.querySelector("title") ?? el.appendChild(document.createElementNS("http://www.w3.org/2000/svg", "title"));
      tip.textContent = counts ? `${labels[z] ?? z}: ${n} ${n === 1 ? "daño" : "daños"}` : labels[z] ?? z;
    });
  }, [highlights, counts, onZoneTap, labels, selected]);

  const pick = (target: EventTarget | null) => {
    const el = (target as Element | null)?.closest?.(".zones > [id]");
    if (el && onZoneTap) onZoneTap(el.id);
  };

  return (
    <div
      ref={ref}
      className={`diagram${onZoneTap ? " tappable" : ""}`}
      onClick={(e) => pick(e.target)}
      onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(e.target); } }}
      dangerouslySetInnerHTML={{ __html: svgRaw }}
    />
  );
}
