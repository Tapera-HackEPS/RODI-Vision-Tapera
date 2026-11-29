"""L5 video pipeline: keyframes (local) and damage proposals from a vision provider."""
from pathlib import Path

import cv2
import numpy as np
import pytest

from rodi_core.ai.provider import ExternalAIDisabled, ProviderError
from rodi_core.damage.video import Keyframe, detect_video_damage, extract_keyframes


def make_video(path: Path, seconds: float = 4.0, fps: int = 10, size=(160, 120)) -> Path:
    """Moving squares; every 3rd frame of each second is blurred, so the sharp one must win."""
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    for i in range(int(seconds * fps)):
        img = np.full((size[1], size[0], 3), 80, np.uint8)
        x = (i * 3) % (size[0] - 30)
        cv2.rectangle(img, (x, 40), (x + 30, 70), (255, 255, 255), -1)
        cv2.putText(img, str(i), (5, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)
        if i % 3:
            img = cv2.GaussianBlur(img, (0, 0), 4)
        w.write(img)
    w.release()
    return path


def test_one_sharp_keyframe_per_second(tmp_path):
    frames = extract_keyframes(make_video(tmp_path / "v.mp4"), step_s=1.0)
    assert len(frames) == 4
    assert [int(f.t) for f in frames] == [0, 1, 2, 3]
    # the sharp frames are i % 3 == 0 -> t = i / 10
    assert all(round(f.t * 10) % 3 == 0 for f in frames)
    assert frames[0].img.shape == (120, 160, 3)


def test_keyframes_capped(tmp_path):
    frames = extract_keyframes(make_video(tmp_path / "v.mp4", seconds=6), step_s=0.5, max_frames=5)
    assert len(frames) == 5 and frames[-1].t > 4  # spread over the whole video, not the first 5


def test_unreadable_video_raises(tmp_path):
    bad = tmp_path / "x.mp4"
    bad.write_bytes(b"not a video")
    with pytest.raises(ValueError):
        extract_keyframes(bad)


def kf(t: float) -> Keyframe:
    return Keyframe(t=t, img=np.zeros((40, 60, 3), np.uint8), sharpness=1.0)


class FakeProvider:
    def __init__(self, per_batch):
        self.per_batch, self.calls = per_batch, []

    def detect_damage(self, frames, hints, labels=None):
        self.calls.append((len(frames), hints))
        out = self.per_batch[len(self.calls) - 1]
        if isinstance(out, Exception):
            raise out
        return out


def det(i, zone, typ="scratch", conf=0.8, desc="Rayada", bbox=None):
    return {"type": typ, "vehicle_area": zone, "description": desc, "severity": "minor",
            "confidence": conf, "image_index": i, "bbox_normalized": bbox}


def test_detections_mapped_to_vocab_time_and_confidence():
    frames = [kf(t) for t in range(4)]
    p = FakeProvider([{"detections": [det(2, "rear_bumper", conf=0.9, bbox=[0.1, 0.2, 0.3, 0.4]),
                                      det(1, "Puerta delantera derecha", typ="dent", conf=0.55),
                                      det(3, "spoiler", conf=0.9)]}])
    dmg, warnings = detect_video_damage(frames, p, batch=6)
    by_zone = {d.zone: d for d in dmg}
    assert set(by_zone) == {"rear_bumper", "front_right_door"}  # unknown zone dropped
    rb = by_zone["rear_bumper"]
    assert (rb.t0, rb.t1, rb.frame_index, rb.confidence, rb.bbox) == (2, 2, 2, "alta", [0.1, 0.2, 0.3, 0.4])
    assert by_zone["front_right_door"].confidence == "media" and by_zone["front_right_door"].type == "dent"
    assert any("spoiler" in w for w in warnings)
    assert "rear_bumper" in " ".join(p.calls[0][1])  # the zone vocabulary is sent as a hint


def test_same_damage_on_neighbouring_frames_is_one_row():
    frames = [kf(t) for t in range(8)]
    p = FakeProvider([
        {"detections": [det(1, "hood", conf=0.6), det(2, "hood", conf=0.9)]},
        {"detections": [det(0, "hood", conf=0.7), det(3, "hood", conf=0.7)]},  # t=4 (merged), t=7 (gap 3 s: merged)
    ])
    dmg, _ = detect_video_damage(frames, p, batch=4)
    assert len(dmg) == 1
    d = dmg[0]
    assert (d.t0, d.t1, d.frame_index, d.confidence) == (1, 7, 2, "alta")  # best frame kept


def test_unknown_type_becomes_other_and_low_confidence_is_baja():
    dmg, _ = detect_video_damage([kf(0)], FakeProvider([{"detections": [det(0, "roof", typ="paint_damage", conf=0.2)]}]))
    assert dmg[0].type == "faded_paint" and dmg[0].confidence == "baja"
    dmg, _ = detect_video_damage([kf(0)], FakeProvider([{"detections": [det(0, "roof", typ="weird", conf=None)]}]))
    assert dmg[0].type == "other" and dmg[0].confidence is None


def test_ai_disabled_and_errors_are_warnings_not_crashes():
    frames = [kf(t) for t in range(3)]
    dmg, w = detect_video_damage(frames, FakeProvider([ExternalAIDisabled("off")]), batch=6)
    assert dmg == [] and w == ["external AI disabled"]
    dmg, w = detect_video_damage(frames, FakeProvider([ProviderError("quota"), {"detections": [det(0, "hood")]}]), batch=2)
    assert [d.t0 for d in dmg] == [2] and any("quota" in x for x in w)


class LabelProvider(FakeProvider):
    def detect_damage(self, frames, hints, labels=None):
        self.labels = labels
        return super().detect_damage(frames, hints, labels)


def test_whole_walkaround_goes_in_one_call_with_time_labels():
    frames = [kf(t) for t in (0, 1.0, 2.5, 61.2)] * 10  # 40 frames
    p = LabelProvider([{"detections": []}])
    detect_video_damage(frames, p)
    assert len(p.calls) == 1 and p.calls[0][0] == 40
    assert p.labels[3] == "Imagen 3 · 1:01"


def test_default_sampling_gives_two_views_per_second(tmp_path):
    frames = extract_keyframes(make_video(tmp_path / "v.mp4", seconds=4))
    assert len(frames) == 8


def test_box_on_the_0_1000_scale_or_inverted_is_fixed_or_dropped():
    frames = [kf(t) for t in range(3)]
    p = FakeProvider([{"detections": [det(0, "hood", bbox=[100, 200, 300, 400]),
                                      det(1, "roof", bbox=[0.6, 0.5, 0.4, 0.7]),
                                      det(2, "tailgate", bbox=[0.1, 0.2, 0.1, 0.2])]}])
    dmg, _ = detect_video_damage(frames, p, batch=6)
    by_zone = {d.zone: d.bbox for d in dmg}
    assert by_zone["hood"] == [0.1, 0.2, 0.3, 0.4]
    assert by_zone["roof"] == [0.4, 0.5, 0.6, 0.7]  # corners swapped: still the same box
    assert by_zone["tailgate"] is None  # zero area: no zoom rather than a wrong one
