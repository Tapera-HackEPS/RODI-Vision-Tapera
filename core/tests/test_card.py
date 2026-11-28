import cv2
import numpy as np
import pytest

from rodi_core.tread.card import CARD, marker_corners_mm, render_card
from synth import crown_y, homography_for, render_scene


def _detect(img):
    params = cv2.aruco.DetectorParameters()
    params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    det = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(CARD.dictionary), params)
    corners, ids, _ = det.detectMarkers(img)
    if ids is None:
        return {}
    return {int(i): c.reshape(4, 2) for i, c in zip(ids.flatten(), corners)}


# --- brief tests -------------------------------------------------------------


def test_markers_detected_on_render():
    img = render_card(px_per_mm=5)
    corners, ids, _ = cv2.aruco.ArucoDetector(
        cv2.aruco.getPredefinedDictionary(CARD.dictionary)
    ).detectMarkers(img)
    assert sorted(ids.flatten().tolist()) == [0, 1, 2, 3]


def test_synth_scene_returns_truth():
    img, truth = render_scene([6.0, 5.0, 4.0], [100, 150, 200])
    assert truth["depths"] == [6.0, 5.0, 4.0] and img.ndim == 3


# --- card spec ---------------------------------------------------------------


def test_card_spec_values():
    assert (CARD.width_mm, CARD.height_mm, CARD.marker_mm) == (297, 180, 30)
    assert CARD.dictionary == cv2.aruco.DICT_4X4_50
    assert CARD.markers == {0: (10, 10), 1: (257, 10), 2: (10, 90), 3: (257, 90)}
    assert CARD.profile_roi_mm == (45, 20, 252, 180)


def test_marker_corners_order_tl_tr_br_bl():
    c = marker_corners_mm(3)
    assert c.shape == (4, 2)
    np.testing.assert_array_equal(c, [[257, 90], [287, 90], [287, 120], [257, 120]])


def test_marker_corners_unknown_id():
    with pytest.raises(KeyError):
        marker_corners_mm(7)


def test_render_card_size_and_scale():
    img = render_card(px_per_mm=5)
    assert img.shape[:2] == (900, 1485)
    found = _detect(img)
    for mid in range(4):
        np.testing.assert_allclose(found[mid], marker_corners_mm(mid) * 5, atol=1.0)


# --- synthetic scene ---------------------------------------------------------


def test_scene_unwarped_markers_match_spec():
    img, truth = render_scene([6.0, 5.0, 4.0], [100, 150, 200])
    assert truth["px_per_mm"] == 5
    assert img.shape == (900, 1485, 3)
    found = _detect(img)
    assert sorted(found) == [0, 1, 2, 3]
    for mid in range(4):
        np.testing.assert_allclose(found[mid], marker_corners_mm(mid) * 5, atol=1.0)


def test_scene_warped_markers_detected_and_large():
    H = homography_for(15, 10, 380)
    img, truth = render_scene([6.0, 5.0, 4.0], [100, 150, 200], H=H)
    assert img.shape == (1200, 1600, 3)
    np.testing.assert_allclose(truth["H_mm_to_px"], H)
    found = _detect(img)
    assert sorted(found) == [0, 1, 2, 3]
    for mid, c in found.items():
        sides = np.linalg.norm(c - np.roll(c, -1, axis=0), axis=1)
        assert sides.min() >= 60, (mid, sides)
        # detected corners agree with the truth homography
        proj = cv2.perspectiveTransform(marker_corners_mm(mid)[None].astype(np.float64), H)[0]
        np.testing.assert_allclose(c, proj, atol=1.5)


def test_truth_roundtrip_through_homography():
    H = homography_for(15, 10, 380)
    _, truth = render_scene([6.0, 5.0, 4.0], [100, 150, 200], H=H)
    Ht = np.asarray(truth["H_mm_to_px"], dtype=np.float64)
    assert Ht.shape == (3, 3)
    for x, d, crown, bottom in zip(
        truth["groove_x_mm"], truth["depths"], truth["crown_y_at_groove_mm"], truth["groove_bottom_y_mm"]
    ):
        pts = np.array([[[x, crown], [x, bottom]]], dtype=np.float64)
        px = cv2.perspectiveTransform(pts, Ht)
        back = cv2.perspectiveTransform(px, np.linalg.inv(Ht))[0]
        assert abs((back[1, 1] - back[0, 1]) - d) < 1e-6


def test_truth_fields():
    _, truth = render_scene([6.0, 5.0], [110, 190], groove_w_mm=10, rib_top_y_mm=112)
    for k in ("depths", "groove_x_mm", "groove_w_mm", "rib_top_y_mm", "px_per_mm", "H_mm_to_px"):
        assert k in truth
    assert truth["groove_x_mm"] == [110, 190]
    assert truth["groove_w_mm"] == [10, 10]
    assert truth["rib_top_y_mm"] == 112
    assert 0 <= truth["crown_sag_mm"] <= 1.5


def test_scene_deterministic_with_seed():
    a, _ = render_scene([6.0], [150], seed=3)
    b, _ = render_scene([6.0], [150], seed=3)
    c, _ = render_scene([6.0], [150], seed=4)
    assert np.array_equal(a, b) and not np.array_equal(a, c)


def test_groove_outside_tread_rejected():
    with pytest.raises(ValueError):
        render_scene([5.0], [52])


def _edge_y_mm(img, H, x_mm, y0, y1, step=0.005):
    """Sample the image along the card line x=x_mm (y0..y1 mm) and return the
    y (mm) where grey first crosses mid-level going from white to rubber."""
    ys = np.arange(y0, y1, step)
    pts = np.stack([np.full_like(ys, x_mm), ys], axis=1)[None]
    px = cv2.perspectiveTransform(pts, np.asarray(H, dtype=np.float64))[0].astype(np.float32)
    grey = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    v = cv2.remap(grey, px[:, 0:1], px[:, 1:2], cv2.INTER_LINEAR)[:, 0]
    hi, lo = np.median(v[:50]), np.median(v[-50:])
    mid = (hi + lo) / 2
    i = int(np.argmax(v < mid))
    return ys[i - 1] + (v[i - 1] - mid) / (v[i - 1] - v[i]) * step


@pytest.mark.parametrize("warped", [False, True])
def test_rendered_edges_match_truth(warped):
    """Geometric exactness: the rubber edge in the pixels sits where truth says."""
    H = homography_for(15, 10, 380) if warped else None
    img, truth = render_scene([6.0, 3.0, 1.5], [100, 150, 200], H=H, noise=0, blur=0)
    Ht = truth["H_mm_to_px"]
    for x, bottom in zip(truth["groove_x_mm"], truth["groove_bottom_y_mm"]):
        assert abs(_edge_y_mm(img, Ht, x, bottom - 3, bottom + 3) - bottom) < 0.02
    for x in (125.0, 175.0):  # rib tops between grooves
        crown = crown_y(truth, x)
        assert abs(_edge_y_mm(img, Ht, x, crown - 3, crown + 3) - crown) < 0.02
