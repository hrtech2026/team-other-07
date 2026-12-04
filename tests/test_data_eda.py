from src.data.eda import EXPECTED_COLUMNS, RAW_PATH, build_summary, load_data, validate_domains
from src.features.feature_config import TARGET_COLUMN, feature_columns
from src.data.split_data import create_split_manifest


def test_ibm_csv_has_expected_shape_and_target_balance():
    data = load_data()
    assert data.shape == (1470, 35)
    assert set(data.columns) == EXPECTED_COLUMNS
    assert data["Attrition"].value_counts().to_dict() == {"No": 1233, "Yes": 237}


def test_ibm_csv_has_no_missing_or_duplicate_rows():
    data = load_data()
    assert int(data.isna().sum().sum()) == 0
    assert int(data.duplicated().sum()) == 0
    assert data["EmployeeNumber"].is_unique


def test_eda_summary_records_provenance_and_constant_columns():
    data = load_data()
    summary = build_summary(data, RAW_PATH)
    assert len(summary["source_sha256"]) == 64
    assert summary["constant_columns"] == ["EmployeeCount", "Over18", "StandardHours"]


def test_domain_constraints_and_feature_exclusions():
    data = load_data()
    assert all(count == 0 for count in validate_domains(data).values())
    features = feature_columns(list(data.columns))
    assert TARGET_COLUMN not in features
    assert not {"EmployeeNumber", "Age", "Gender", "MaritalStatus"} & set(features)


def test_split_manifest_is_reproducible_and_stratified():
    manifest = create_split_manifest()
    assert len(manifest["train_positions"]) == 1176
    assert len(manifest["test_positions"]) == 294
    assert set(manifest["train_positions"]).isdisjoint(manifest["test_positions"])
    assert manifest["train_target_counts"] == {"No": 986, "Yes": 190}
    assert manifest["test_target_counts"] == {"No": 247, "Yes": 47}
