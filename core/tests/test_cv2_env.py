import cv2


def test_cv2_has_aruco():
    assert hasattr(cv2.aruco, "ArucoDetector")
    assert cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50) is not None
