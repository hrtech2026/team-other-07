import pandas as pd

from src.data.generate_synthetic_kpi import generate_history


def test_synthetic_kpi_is_reproducible_and_separate_from_target():
    source = pd.DataFrame({"EmployeeNumber": [10, 20], "Attrition": ["Yes", "No"]})
    left = generate_history(source, seed=5, months=6)
    right = generate_history(source, seed=5, months=6)
    pd.testing.assert_frame_equal(left, right)
    reversed_target = source.assign(Attrition=["No", "Yes"])
    pd.testing.assert_frame_equal(left, generate_history(reversed_target, seed=5, months=6))
    assert len(left) == 12
    assert "Attrition" not in left.columns
    assert left.groupby("employee_id").size().eq(6).all()
    assert left["kpi_completion_pct"].between(55, 125).all()
