import numpy as np
import pandas as pd

from src.models.analyze_features_errors import group_errors


def test_error_rates_use_actual_class_and_hide_small_denominators():
    X = pd.DataFrame({"OverTime": ["Yes"] * 40, "JobSatisfaction": [1] * 40,
                      "YearsAtCompany": [2] * 40})
    y = pd.Series([1] * 10 + [0] * 30)
    predictions = np.array([0] * 4 + [1] * 6 + [1] * 6 + [0] * 24)
    row = next(item for item in group_errors(X, y, predictions) if item["feature"] == "OverTime")
    assert (row["fn"], row["fp"]) == (4, 6)
    assert row["fnr"] is None
    assert row["fpr"] == 0.2


def test_small_groups_are_omitted():
    X = pd.DataFrame({"OverTime": ["Yes"] * 29, "JobSatisfaction": [1] * 29,
                      "YearsAtCompany": [2] * 29})
    assert group_errors(X, pd.Series([0] * 29), np.zeros(29, dtype=int)) == []
