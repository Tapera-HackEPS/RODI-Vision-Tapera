import json

from rodi_core.contract.v1 import (
    Calibration,
    Envelope,
    Flags,
    L1Result,
    L3Result,
    write_envelope,
)


def test_l1_envelope_keeps_null_fields(tmp_path):
    env = Envelope[L1Result](level=1, element_id="t1", status="failed", result=None,
                             confidence=0.0, warnings=["unreadable"], engine="regex", processing_ms=3)
    data = json.loads(write_envelope(env, tmp_path).read_text())
    assert data["result"] is None and data["schema_version"] == "1.0"
    assert (tmp_path / "t1.json").exists()


def test_flags_alias_3pmsf(tmp_path):
    r = L1Result(raw_input="x", size=None, dot=None, flags=Flags(three_pmsf=True))
    data = json.loads(write_envelope(Envelope[L1Result](level=1, element_id="a", status="partial",
                      result=r, confidence=.5, warnings=[], engine="regex", processing_ms=1), tmp_path).read_text())
    assert data["result"]["flags"]["3pmsf"] is True and data["result"]["size"] is None


def test_l3_roundtrip():
    r = L3Result(depth_mm={"inner": 5.2, "centre": None, "outer": 5.0}, min_mm=5.0, traffic_light="OK",
                 per_zone_confidence={}, per_zone_spread_mm={}, images=[], calibration=Calibration(),
                 orientation="unknown")
    assert L3Result.model_validate_json(r.model_dump_json()) == r


def test_write_envelope_rejects_path_traversal(tmp_path):
    import pytest

    for bad in ("../x", "a/b"):
        env = Envelope[L1Result](level=1, element_id=bad, status="failed", result=None,
                                 confidence=0.0, warnings=[], engine="regex", processing_ms=1)
        with pytest.raises(ValueError):
            write_envelope(env, tmp_path)
