"""Adapters from our envelope to the organisers' grader format."""
from __future__ import annotations

from .v1 import Envelope


def to_grader_format(env: Envelope) -> dict:
    """Identity for now; reshape here if the grader format differs."""
    return env.model_dump(mode="json", by_alias=True, exclude_none=False)
