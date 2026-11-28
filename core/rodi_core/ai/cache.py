from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path


class DiskCache:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    @staticmethod
    def key(key_parts: tuple) -> str:
        h = hashlib.sha256()
        for part in key_parts:
            data = part if isinstance(part, bytes) else str(part).encode("utf-8")
            h.update(len(data).to_bytes(8, "big"))  # length prefix: no ambiguity between parts
            h.update(data)
        return h.hexdigest()

    def get_or_call(self, key_parts: tuple, fn: Callable[[], dict]) -> dict:
        f = self.path / f"{self.key(key_parts)}.json"
        if f.exists():
            try:
                return json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass  # corrupt entry: recompute
        value = fn()
        self.path.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(value), encoding="utf-8")
        tmp.replace(f)
        return value
