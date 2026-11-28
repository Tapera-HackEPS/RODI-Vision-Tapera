import { useEffect, useRef, useState } from "react";
import { BAND, GUIDE_FRAC, guideCrop, sidewallCrop } from "./guideCrop";


type Caps = MediaTrackCapabilities & { zoom?: { min: number; max: number; step?: number }; torch?: boolean };

/** Full-screen live camera with a guide (coin circle or sidewall band). Falls back to a message when the browser can't open the camera. */
export function LiveCamera({ title, guide = "coin", onCapture, onClose }: {
  title: string; guide?: "coin" | "sidewall"; onCapture: (f: File) => void; onClose: () => void;
}) {
  const video = useRef<HTMLVideoElement>(null);
  const [track, setTrack] = useState<MediaStreamTrack | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [shot, setShot] = useState<{ file: File; url: string } | null>(null);
  const [zoom, setZoom] = useState<number | null>(null);
  const [torch, setTorch] = useState(false);

  useEffect(() => {
    if (!navigator.mediaDevices?.getUserMedia) {
      setProblem(window.isSecureContext
        ? "Este navegador no puede abrir la cámara en directo. Usa «Subir foto»."
        : "El navegador no puede abrir la cámara en directo sin HTTPS. Abre la app con https:// o usa «Subir foto».");
      return;
    }
    let stream: MediaStream | null = null;
    let cancelled = false;
    navigator.mediaDevices.getUserMedia({
      audio: false,
      video: { facingMode: { ideal: "environment" }, width: { ideal: 3840 }, height: { ideal: 2160 } },
    }).then((s) => {
      if (cancelled) { s.getTracks().forEach((t) => t.stop()); return; }
      stream = s;
      const t = s.getVideoTracks()[0];
      setTrack(t);
      const caps = (t.getCapabilities?.() ?? {}) as Caps;
      if (caps.zoom) setZoom(caps.zoom.min);
      if (video.current) { video.current.srcObject = s; void video.current.play().catch(() => {}); }
    }).catch((e: DOMException) => {
      setProblem(e.name === "NotAllowedError"
        ? "Has denegado el permiso de la cámara. Actívalo en los ajustes del navegador o usa «Subir foto»."
        : "No se ha podido abrir la cámara. Usa «Subir foto».");
    });
    return () => { cancelled = true; stream?.getTracks().forEach((t) => t.stop()); };
  }, []);

  useEffect(() => () => { if (shot) URL.revokeObjectURL(shot.url); }, [shot]);

  const caps = (track?.getCapabilities?.() ?? {}) as Caps;
  const apply = (c: Record<string, unknown>) => track?.applyConstraints({ advanced: [c as MediaTrackConstraintSet] }).catch(() => {});

  function capture() {
    const v = video.current;
    if (!v || !v.videoWidth) return;
    const r = v.getBoundingClientRect();
    const c = guide === "coin"
      ? (({ sx, sy, side }) => ({ sx, sy, w: side, h: side }))(guideCrop(v.videoWidth, v.videoHeight, r.width, r.height))
      : sidewallCrop(v.videoWidth, v.videoHeight, r.width, r.height);
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(c.w); canvas.height = Math.round(c.h);
    canvas.getContext("2d")!.drawImage(v, c.sx, c.sy, c.w, c.h, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((b) => {
      if (!b) return;
      const file = new File([b], `${guide === "coin" ? "moneda" : "flanco"}-${Date.now()}.jpg`, { type: "image/jpeg" });
      setShot({ file, url: URL.createObjectURL(b) });
    }, "image/jpeg", 0.95);
  }

  return (
    <div className="camera" role="dialog" aria-modal="true" aria-label={`Cámara: ${title}`}>
      <div className="camera-top">
        <b>{title}</b>
        <button type="button" onClick={onClose}>Cerrar</button>
      </div>

      {problem ? (
        <p className="camera-problem" role="alert">{problem}</p>
      ) : shot ? (
        <>
          <img className="camera-view" src={shot.url} alt="Foto tomada" style={{ objectFit: "contain" }} />
          <div className="camera-bar">
            <button type="button" onClick={() => setShot(null)}>Repetir</button>
            <button type="button" className="primary" onClick={() => onCapture(shot.file)}>Usar foto</button>
          </div>
        </>
      ) : (
        <>
          <video ref={video} className="camera-view" playsInline muted autoPlay />
          <svg className="camera-guide" viewBox="0 0 100 100" preserveAspectRatio="xMidYMid meet" aria-hidden="true">
            {guide === "coin" ? (
              <>
                <circle cx="50" cy="50" r={GUIDE_FRAC * 50} />
                <line x1="10" x2="90" y1={50 + GUIDE_FRAC * 25} y2={50 + GUIDE_FRAC * 25} />
              </>
            ) : (
              <rect x={50 - BAND.w * 50} y={50 - BAND.h * 50} width={BAND.w * 100} height={BAND.h * 100} rx="2" />
            )}
          </svg>
          <p className="camera-hint">
            {guide === "coin"
              ? "Que la moneda llene el círculo y se vea redonda. La goma tapa la parte de abajo (línea)."
              : "Pon la medida (ej. 205/55 R16) dentro del rectángulo, recta y nítida. Luego haz otra foto del DOT."}
          </p>
          <div className="camera-bar">
            {caps.zoom && zoom != null && (
              <label className="camera-zoom">Zoom
                <input type="range" min={caps.zoom.min} max={Math.min(caps.zoom.max, 5)} step={caps.zoom.step || 0.1} value={zoom}
                  onChange={(e) => { const z = Number(e.target.value); setZoom(z); void apply({ zoom: z }); }} />
              </label>
            )}
            {caps.torch && (
              <button type="button" aria-pressed={torch} onClick={() => { setTorch(!torch); void apply({ torch: !torch }); }}>
                {torch ? "Apagar luz" : "Luz"}
              </button>
            )}
            <button type="button" className="camera-shutter" aria-label="Hacer foto" onClick={capture} disabled={!track} />
          </div>
        </>
      )}
    </div>
  );
}
