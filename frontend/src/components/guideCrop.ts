export const GUIDE_FRAC = 0.45; // guide circle diameter, as a share of the screen's short side
const CROP_FACTOR = 2.2; // sent image = this many guide diameters (less background for the detector)

/** On-screen guide circle -> square crop in video pixels. The video is shown with object-fit: cover, centred. */
export function guideCrop(videoW: number, videoH: number, viewW: number, viewH: number, frac = GUIDE_FRAC) {
  const scale = Math.max(viewW / videoW, viewH / videoH);
  const guideDiameter = (frac * Math.min(viewW, viewH)) / scale;
  const side = Math.min(videoW, videoH, CROP_FACTOR * guideDiameter);
  return { guideDiameter, side, sx: (videoW - side) / 2, sy: (videoH - side) / 2 };
}

export const BAND = { w: 0.85, h: 0.28 }; // sidewall guide band, as shares of the screen's short side
const BAND_MARGIN = 1.3;

/** On-screen sidewall band -> centred crop in video pixels (band plus a margin, so the OCR sees whole characters). */
export function sidewallCrop(videoW: number, videoH: number, viewW: number, viewH: number) {
  const scale = Math.max(viewW / videoW, viewH / videoH);
  const short = Math.min(viewW, viewH);
  const w = Math.min(videoW, (BAND_MARGIN * BAND.w * short) / scale);
  const h = Math.min(videoH, (BAND_MARGIN * BAND.h * short) / scale);
  return { w, h, sx: (videoW - w) / 2, sy: (videoH - h) / 2 };
}
