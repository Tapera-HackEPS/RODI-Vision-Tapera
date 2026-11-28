"""Controlled damage vocabulary. Zone ids match the <path id> in car_diagram.svg."""
from __future__ import annotations

ZONE_LABELS: dict[str, str] = {
    "front_bumper": "Paragolpes delantero",
    "rear_bumper": "Paragolpes trasero",
    "hood": "Capó",
    "roof": "Techo",
    "tailgate": "Portón trasero",
    "windshield": "Parabrisas",
    "front_left_door": "Puerta delantera izquierda",
    "front_right_door": "Puerta delantera derecha",
    "rear_left_door": "Puerta trasera izquierda",
    "rear_right_door": "Puerta trasera derecha",
    "left_front_fender": "Aleta delantera izquierda",
    "right_front_fender": "Aleta delantera derecha",
    "left_rear_quarter": "Aleta trasera izquierda",
    "right_rear_quarter": "Aleta trasera derecha",
    "front_left_wheel": "Rueda delantera izquierda",
    "front_right_wheel": "Rueda delantera derecha",
    "rear_left_wheel": "Rueda trasera izquierda",
    "rear_right_wheel": "Rueda trasera derecha",
    "left_mirror": "Retrovisor izquierdo",
    "right_mirror": "Retrovisor derecho",
    "left_headlight": "Faro izquierdo",
    "right_headlight": "Faro derecho",
    "left_taillight": "Piloto trasero izquierdo",
    "right_taillight": "Piloto trasero derecho",
    "left_sill": "Talonera izquierda",
    "right_sill": "Talonera derecha",
    "roof_left_edge": "Borde del techo, lado izquierdo",
    "roof_right_edge": "Borde del techo, lado derecho",
    "fuel_cap": "Tapa de combustible",
}
ZONES: list[str] = list(ZONE_LABELS)

# Group -> zones; drives "Sin daños apreciables en: ...".
ZONE_GROUPS: dict[str, list[str]] = {
    "frontal": ["front_bumper", "left_headlight", "right_headlight"],
    "capó": ["hood"],
    "lateral izquierdo": ["front_left_door", "rear_left_door", "left_front_fender",
                          "left_rear_quarter", "left_mirror", "left_sill"],
    "lateral derecho": ["front_right_door", "rear_right_door", "right_front_fender",
                        "right_rear_quarter", "right_mirror", "right_sill", "fuel_cap"],
    "trasera": ["rear_bumper", "tailgate", "left_taillight", "right_taillight"],
    "techo": ["roof", "roof_left_edge", "roof_right_edge"],
    "lunas": ["windshield"],
    "ruedas": ["front_left_wheel", "front_right_wheel", "rear_left_wheel", "rear_right_wheel"],
}

TYPE_LABELS: dict[str, str] = {
    "scratch": "Rayada",
    "dent": "Abolladura",
    "chip": "Picotazo",
    "crack": "Grieta",
    "broken_part": "Pieza rota",
    "missing_part": "Pieza que falta",
    "faded_paint": "Pintura deteriorada",
    "wheel_damage": "Llanta dañada",
    "other": "Otro",
}
DAMAGE_TYPES: list[str] = list(TYPE_LABELS)

SEVERITY_LABELS = {"minor": "Leve", "moderate": "Moderado", "severe": "Grave", "unknown": "Sin valorar"}
SEVERITIES: list[str] = list(SEVERITY_LABELS)

CONFIDENCE_LABELS = {"alta": "Alta", "media": "Media", "baja": "Baja"}
CONFIDENCES: list[str] = list(CONFIDENCE_LABELS)

STATUS_LABELS = {"confirmed": "Confirmado", "pending": "Pendiente de verificar"}


def vocab() -> dict:
    return {
        "zones": ZONE_LABELS, "groups": ZONE_GROUPS, "types": TYPE_LABELS,
        "severities": SEVERITY_LABELS, "confidences": CONFIDENCE_LABELS, "statuses": STATUS_LABELS,
    }
