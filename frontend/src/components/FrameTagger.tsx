import { useState } from "react";
import type { Frame, Vocab } from "../api/types";
import { clock } from "../app/labels";

/** A video keyframe full screen: tap where the damage is, then say which part of the car it is. */
export function FrameTagger({ frame, vocab, onPick, onClose }: {
  frame: Frame; vocab: Vocab; onClose: () => void;
  onPick: (zone: string, point: [number, number] | null) => void;
}) {
  const [point, setPoint] = useState<[number, number] | null>(null);
  const name = `Fotograma ${clock(frame.t)}`;
  return (
    <div className="camera" role="dialog" aria-modal="true" aria-label={name}>
      <div className="camera-top">
        <b>{clock(frame.t)}</b>
        <button type="button" onClick={onClose}>Cerrar</button>
      </div>
      <div className="tagger-img">
        <img src={`/api/media/${frame.media_id}`} alt={name} onClick={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          const clamp = (v: number) => Math.min(1, Math.max(0, Math.round(v * 1000) / 1000));
          setPoint([clamp((e.clientX - r.left) / r.width), clamp((e.clientY - r.top) / r.height)]);
        }} />
        {point && <span className="tagger-mark" style={{ left: `${point[0] * 100}%`, top: `${point[1] * 100}%` }} />}
      </div>
      <div className="camera-bar tagger-bar">
        <p className="muted-light" style={{ margin: 0 }}>{point ? "Ahora elige qué parte del coche es." : "Toca el daño en la foto."}</p>
        <label htmlFor="tag-zone" className="sr-only">Zona del daño</label>
        <select id="tag-zone" value="" onChange={(e) => e.target.value && onPick(e.target.value, point)}>
          <option value="">Zona del daño…</option>
          {Object.entries(vocab.groups).map(([g, zs]) => (
            <optgroup key={g} label={g.charAt(0).toUpperCase() + g.slice(1)}>
              {zs.map((z) => <option key={z} value={z}>{vocab.zones[z] ?? z}</option>)}
            </optgroup>
          ))}
        </select>
      </div>
    </div>
  );
}
