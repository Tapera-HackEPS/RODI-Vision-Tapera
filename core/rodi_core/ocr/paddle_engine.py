"""PaddleOCR and RapidOCR (ONNX drop-in) engines. Models load once, at construction."""
from __future__ import annotations

import numpy as np

from rodi_core.contract.v1 import OcrToken


class PaddleEngine:
    name = "paddleocr"

    def __init__(self) -> None:
        from paddleocr import PaddleOCR  # ImportError here triggers the rapid fallback

        self._ocr = PaddleOCR(use_angle_cls=False, lang="en", show_log=False)

    def read(self, img: np.ndarray) -> list[OcrToken]:
        res = self._ocr.ocr(img, cls=False)
        tokens: list[OcrToken] = []
        for page in res or []:
            for line in page or []:
                text, conf = line[1]
                if str(text).strip():
                    tokens.append(OcrToken(text=str(text), conf=float(conf)))
        return tokens


class RapidEngine:
    name = "rapidocr"

    def __init__(self) -> None:
        from rapidocr_onnxruntime import RapidOCR

        self._ocr = RapidOCR()

    def read(self, img: np.ndarray) -> list[OcrToken]:
        # Lower box threshold: embossed black-on-black text gives weak detection maps.
        res, _ = self._ocr(img, box_thresh=0.3)
        tokens: list[OcrToken] = []
        for line in res or []:
            text, conf = line[1], line[2]
            if str(text).strip():
                tokens.append(OcrToken(text=str(text), conf=float(conf)))
        return tokens
