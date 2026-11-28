"""ETRTO load-index and speed-rating lookup tables."""
from __future__ import annotations

_LOAD_KG = [
    250, 257, 265, 272, 280, 290, 300, 307, 315, 325,  # 60-69
    335, 345, 355, 365, 375, 387, 400, 412, 425, 437,  # 70-79
    450, 462, 475, 487, 500, 515, 530, 545, 560, 580,  # 80-89
    600, 615, 630, 650, 670, 690, 710, 730, 750, 775,  # 90-99
    800, 825, 850, 875, 900, 925, 950, 975, 1000, 1030,  # 100-109
    1060, 1090, 1120, 1150, 1180, 1215, 1250, 1285, 1320, 1360,  # 110-119
    1400, 1450, 1500, 1550, 1600, 1650, 1700,  # 120-126
]
LOAD_INDEX_KG: dict[int, int] = {60 + i: kg for i, kg in enumerate(_LOAD_KG)}

SPEED_KMH: dict[str, int] = {
    "L": 120, "M": 130, "N": 140, "P": 150, "Q": 160, "R": 170, "S": 180,
    "T": 190, "U": 200, "H": 210, "V": 240, "W": 270, "Y": 300,
}


def load_kg(li: int) -> int | None:
    return LOAD_INDEX_KG.get(li)


def speed_kmh(sr: str) -> int | None:
    return SPEED_KMH.get(sr.upper())
