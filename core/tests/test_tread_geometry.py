import time

import cv2
import numpy as np
import pytest

from rodi_core.tread.grooves import Groove, find_grooves
from rodi_core.tread.quality import check_quality
from rodi_core.tread.rectify import CardPose, detect_card, rectify
from rodi_core.tread.silhouette import extract_profile
from synth import homography_for, render_scene

PPM = 20


def _measure(img):
    pose = detect_card(img)
    assert pose is not None
    prof = extract_profile(rectify(img, pose, PPM), PPM)
    grooves, span = find_grooves(prof, PPM)
    return pose, sorted(grooves, key=lambda g: g.x_center_mm), span


def _errors(got, truth):
    assert len(got) == len(truth["depths"]), [g.x_center_mm for g in got]
    return [abs(g.depth_mm - d) for g, d in zip(got, truth["depths"])]


# --- brief tests -------------------------------------------------------------

H_TILT = homography_for(yaw_deg=15, pitch_deg=10, dist_mm=380)  # helper in synth.py


@pytest.mark.parametrize("H", [None, H_TILT], ids=["flat", "tilted"])
def test_groove_depths_within_0_1mm(H):
    img, t = render_scene([6.0, 5.0, 3.2], [100, 150, 200], H=H)
    pose = detect_card(img)
    assert pose and check_quality(img, pose) == []
    prof = extract_profile(rectify(img, pose), 20)
    grooves, span = find_grooves(prof, 20)
    got = sorted(grooves, key=lambda g: g.x_center_mm)
    assert len(got) == 3
    assert [round(abs(g.depth_mm - d), 2) <= 0.1 for g, d in zip(got, t["depths"])] == [True] * 3


def test_no_card_returns_none():
    assert detect_card(np.full((800, 1200, 3), 128, np.uint8)) is None


def test_blurry_rejected():
    img, _ = render_scene([6, 5, 4], [100, 150, 200], blur=9.0)
    assert "blurry" in check_quality(img, detect_card(img))


def test_strong_tilt_rejected():
    img, _ = render_scene([6, 5, 4], [100, 150, 200], H=homography_for(yaw_deg=40, pitch_deg=0, dist_mm=380))
    assert "card_tilted" in check_quality(img, detect_card(img))


# --- pose and quality gate ---------------------------------------------------


def test_pose_fields_flat():
    img, _ = render_scene([6, 5, 4], [100, 150, 200])
    pose = detect_card(img)
    assert isinstance(pose, CardPose)
    assert pose.n_markers == 4
    assert pose.reproj_px < 0.5
    assert pose.min_marker_px == pytest.approx(150, abs=2)
    assert pose.tilt_deg < 3


def test_pose_matches_truth_homography():
    img, t = render_scene([6, 5, 4], [100, 150, 200], H=H_TILT)
    pose = detect_card(img)
    H_mm_to_px = t["H_mm_to_px"]
    pts = np.array([[60, 30], [240, 30], [60, 175], [240, 175], [148.5, 110]], np.float64)
    px = (H_mm_to_px @ np.c_[pts, np.ones(len(pts))].T).T
    px = px[:, :2] / px[:, 2:]
    back = (pose.H_img_to_mm @ np.c_[px, np.ones(len(px))].T).T
    back = back[:, :2] / back[:, 2:]
    assert np.abs(back - pts).max() < 0.1  # mm


def test_tilt_estimate_ranges():
    img, _ = render_scene([6, 5, 4], [100, 150, 200], H=H_TILT)
    assert 15 <= detect_card(img).tilt_deg <= 19
    img, _ = render_scene([6, 5, 4], [100, 150, 200], H=homography_for(yaw_deg=40, pitch_deg=0, dist_mm=380))
    assert detect_card(img).tilt_deg > 25


def test_check_quality_without_card():
    img = np.full((800, 1200, 3), 128, np.uint8)
    assert check_quality(img, None) == ["card_not_found"]


def test_three_markers_enough_two_not():
    img, _ = render_scene([6, 5, 4], [100, 150, 200])
    s = 5  # px/mm, unwarped
    one_hidden = img.copy()
    one_hidden[round(10 * s) - 5 : round(40 * s) + 5, round(257 * s) - 5 : round(287 * s) + 5] = 128
    pose = detect_card(one_hidden)
    assert pose is not None and pose.n_markers == 3
    two_hidden = one_hidden.copy()
    two_hidden[round(90 * s) - 5 : round(120 * s) + 5, round(257 * s) - 5 : round(287 * s) + 5] = 128
    assert detect_card(two_hidden) is None


def test_small_markers_rejected():
    # 1.5 px/mm: a 30 mm marker is ~45 px (< 60 px)
    img, _ = render_scene([6, 5, 4], [100, 150, 200], px_per_mm=1.5, blur=0.5)
    pose = detect_card(img)
    assert pose is not None
    assert "markers_too_small" in check_quality(img, pose)


def test_reprojection_error_flagged():
    img, _ = render_scene([6, 5, 4], [100, 150, 200])
    pose = detect_card(img)
    bad = CardPose(pose.H_img_to_mm, 2.0, pose.min_marker_px, pose.tilt_deg, pose.n_markers)
    assert check_quality(img, bad) == ["reprojection_error"]


@pytest.mark.parametrize("H", [None, H_TILT], ids=["flat", "tilted"])
def test_default_blur_passes_gate(H):
    img, _ = render_scene([6, 5, 4], [100, 150, 200], H=H)
    assert "blurry" not in check_quality(img, detect_card(img))


def test_blurry_tilted_rejected():
    img, _ = render_scene([6, 5, 4], [100, 150, 200], H=H_TILT, blur=9.0)
    pose = detect_card(img)  # may be None: the detector can give up on a very blurred card
    assert set(check_quality(img, pose)) & {"card_not_found", "blurry"}


def test_blur_5_tilted_rejected_as_blurry():
    # measured: edge sigma ~4.6 px (> 3.75) and depth error ~0.13 mm if it were accepted
    img, _ = render_scene([6, 5, 4], [100, 150, 200], H=H_TILT, blur=5.0)
    assert "blurry" in check_quality(img, detect_card(img))


def _contrast(img, k):
    f = img.astype(np.float32)
    m = f.mean()
    return np.clip(m + k * (f - m), 0, 255).round().astype(np.uint8)


def _unsharp(img, amount=1.5, sigma=2.0):
    f = img.astype(np.float32)
    return np.clip(f + amount * (f - cv2.GaussianBlur(f, (0, 0), sigma)), 0, 255).round().astype(np.uint8)


@pytest.mark.parametrize("H", [None, H_TILT], ids=["flat", "tilted"])
@pytest.mark.parametrize("k", [0.4, 0.25])
def test_low_contrast_not_blurry(H, k):
    img, _ = render_scene([6, 5, 4], [100, 150, 200], H=H)
    img = _contrast(img, k)
    pose = detect_card(img)
    assert pose is not None
    assert "blurry" not in check_quality(img, pose)


@pytest.mark.parametrize("H", [None, H_TILT], ids=["flat", "tilted"])
def test_blur_5_with_unsharp_mask_is_blurry(H):
    img, _ = render_scene([6, 5, 4], [100, 150, 200], H=H, blur=5.0)
    img = _unsharp(img)
    assert "blurry" in check_quality(img, detect_card(img))


@pytest.mark.parametrize("H", [None, H_TILT], ids=["flat", "tilted"])
def test_sharpened_default_still_passes(H):
    img, _ = render_scene([6, 5, 4], [100, 150, 200], H=H)
    img = _unsharp(img)
    assert check_quality(img, detect_card(img)) == []


def _rescale(img, f):
    return cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC if f > 1 else cv2.INTER_AREA)


@pytest.mark.parametrize("H", [None, H_TILT], ids=["flat", "tilted"])
@pytest.mark.parametrize("f", [3, 4])
def test_upscaled_sharp_scene_passes(H, f):
    # upscaling adds no blur in mm: a 12-48 MP phone shot has 300-600 px markers
    img, _ = render_scene([6, 5, 4], [100, 150, 200], H=H)
    img = _rescale(img, f)
    pose = detect_card(img)
    assert pose is not None
    assert check_quality(img, pose) == []


@pytest.mark.parametrize("H", [None, H_TILT], ids=["flat", "tilted"])
@pytest.mark.parametrize("f", [1, 3])
def test_blur_5_unsharp_flagged_at_any_scale(H, f):
    img, _ = render_scene([6, 5, 4], [100, 150, 200], H=H, blur=5.0)
    img = _rescale(_unsharp(img), f) if f != 1 else _unsharp(img)
    assert "blurry" in check_quality(img, detect_card(img))


@pytest.mark.parametrize("H,side", [(None, 150), (H_TILT, 96)], ids=["flat", "tilted"])
def test_small_markers_65px_pass(H, side):
    img, _ = render_scene([6, 5, 4], [100, 150, 200], H=H)
    img = _rescale(img, 65 / side)
    pose = detect_card(img)
    assert pose is not None and 60 <= pose.min_marker_px <= 70
    assert check_quality(img, pose) == []


def test_reprojection_gate_is_scale_aware():
    img, _ = render_scene([6, 5, 4], [100, 150, 200])
    pose = detect_card(img)
    # 2 px at 150 px markers = 0.4 mm -> rejected; the same 2 px at 600 px markers = 0.1 mm -> fine
    big = _rescale(img, 4)
    pose4 = detect_card(big)
    ok = CardPose(pose4.H_img_to_mm, 2.0, pose4.min_marker_px, pose4.tilt_deg, pose4.n_markers, pose4.marker_corners_px)
    assert "reprojection_error" not in check_quality(big, ok)
    bad = CardPose(pose.H_img_to_mm, 2.0, pose.min_marker_px, pose.tilt_deg, pose.n_markers, pose.marker_corners_px)
    assert "reprojection_error" in check_quality(img, bad)


# --- profile / grooves -------------------------------------------------------


def test_max_crown_sag_within_0_1mm():
    img, t = render_scene([6.0, 5.0, 3.2], [100, 150, 200], crown_sag_mm=1.5)
    _, got, _ = _measure(img)
    assert max(_errors(got, t)) <= 0.1


def test_max_crown_sag_tilted_within_0_1mm():
    img, t = render_scene([6.0, 4.0, 7.0], [85, 148, 212], H=H_TILT, crown_sag_mm=1.5, seed=3)
    _, got, _ = _measure(img)
    assert max(_errors(got, t)) <= 0.1


def test_illegal_shallow_groove_measured():
    img, t = render_scene([1.2, 5.0, 3.0], [100, 150, 200])
    _, got, _ = _measure(img)
    assert max(_errors(got, t)) <= 0.1


def test_noisy_scene_within_0_15mm():
    img, t = render_scene([6.0, 5.0, 3.2], [100, 150, 200], noise=6.0, blur=1.5, seed=7)
    _, got, _ = _measure(img)
    assert max(_errors(got, t)) <= 0.15


def test_four_grooves_mixed_widths():
    img, t = render_scene([7.5, 2.4, 4.5, 6.2], [80, 120, 170, 215], groove_w_mm=[6, 10, 4, 12], H=H_TILT)
    _, got, _ = _measure(img)
    assert max(_errors(got, t)) <= 0.1
    for g, x, w in zip(got, t["groove_x_mm"], t["groove_w_mm"]):
        assert abs(g.x_center_mm - x) < 0.5
        assert abs(g.width_mm - w) < 1.0


def test_span_and_groove_positions_on_image():
    img, t = render_scene([6.0, 5.0, 3.2], [100, 150, 200])
    _, got, span = _measure(img)
    assert [round(g.x_center_mm) for g in got] == [100, 150, 200]
    assert 49 <= span[0] <= 53 and 244 <= span[1] <= 248


def test_extract_profile_nan_without_rubber():
    img, _ = render_scene([6.0, 5.0, 3.2], [100, 150, 200])
    prof = extract_profile(rectify(img, detect_card(img), PPM), PPM)
    x = 45 + (np.arange(prof.size) + 0.5) / PPM
    assert np.isnan(prof[x < 49]).all()  # ruler zone, not rubber
    assert np.isnan(prof[x > 248]).all()
    mid = (x > 120) & (x < 140)  # rib between grooves: crown ~110 mm
    assert np.nanmax(np.abs(prof[mid] - 110)) < 0.15


def _synthetic_profile(depths, xs, w=8.0, noise=0.02, seed=0, sag=1.0):
    ppm = PPM
    n = round((252 - 45) * ppm)
    x = 45 + (np.arange(n) + 0.5) / ppm
    crown = 110 + sag * ((x - 148.5) / 98.5) ** 2
    y = crown.copy()
    for d, gx in zip(depths, xs):
        m = np.abs(x - gx) < w / 2
        y[m] = 110 + sag * ((gx - 148.5) / 98.5) ** 2 + d
    y += np.random.default_rng(seed).normal(0, noise, n)
    y[(x < 50) | (x >= 247)] = np.nan
    return y


def test_find_grooves_on_synthetic_profile():
    depths, xs = [6.0, 1.2, 4.4, 8.5], [80, 120, 170, 215]
    grooves, span = find_grooves(_synthetic_profile(depths, xs), PPM)
    got = sorted(grooves, key=lambda g: g.x_center_mm)
    assert len(got) == 4
    for g, d, x in zip(got, depths, xs):
        assert isinstance(g, Groove)
        assert abs(g.depth_mm - d) <= 0.05
        assert abs(g.x_center_mm - x) < 0.2
        assert abs(g.width_mm - 8) < 0.3
    assert abs(span[0] - 50) <= 1 and abs(span[1] - 247) <= 1


def test_find_grooves_ignores_shallow_and_too_wide():
    prof = _synthetic_profile([0.5], [100])  # 0.5 mm < 0.8 mm threshold
    assert find_grooves(prof, PPM)[0] == []
    prof = _synthetic_profile([5.0], [150], w=30)  # 30 mm > 20 mm
    assert find_grooves(prof, PPM)[0] == []


def test_find_grooves_all_nan():
    grooves, span = find_grooves(np.full(4140, np.nan), PPM)
    assert grooves == []
    assert all(np.isnan(v) for v in span)


def test_pipeline_fast_enough():
    img, _ = render_scene([6.0, 5.0, 3.2], [100, 150, 200], H=H_TILT)
    t0 = time.perf_counter()
    pose = detect_card(img)
    check_quality(img, pose)
    find_grooves(extract_profile(rectify(img, pose, PPM), PPM), PPM)
    assert time.perf_counter() - t0 < 2.0
