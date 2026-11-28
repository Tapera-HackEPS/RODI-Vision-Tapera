from rodi_score.eval_l5 import score_video


def test_recall_and_precision_by_zone():
    truth = [{"zones": ["front_bumper"]}, {"zones": ["tailgate", "rear_bumper"]}, {"zones": ["roof"]}]
    found = ["rear_bumper", "front_bumper", "hood"]
    s = score_video(truth, found)
    assert (s["hits"], s["truth"], s["detections"], s["false_positives"]) == (2, 3, 3, 1)
    assert s["missed"] == [["roof"]] and s["extra"] == ["hood"]


def test_one_detection_can_cover_several_truth_rows_of_the_same_zone():
    truth = [{"zones": ["rear_bumper"]}, {"zones": ["rear_bumper"]}]
    s = score_video(truth, ["rear_bumper"])
    assert s["hits"] == 2 and s["false_positives"] == 0
