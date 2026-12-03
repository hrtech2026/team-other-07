"""Воспроизводимое стратифицированное разделение для эксперимента."""

from __future__ import annotations

import json
from pathlib import Path

from sklearn.model_selection import train_test_split

from src.data.eda import RAW_PATH, load_data
from src.features.feature_config import TARGET_COLUMN, feature_columns


ROOT = Path(__file__).resolve().parents[2]
OUTPUT_PATH = ROOT / "data" / "processed" / "split_manifest.json"
RANDOM_STATE = 42
TEST_SIZE = 0.2


def create_split_manifest() -> dict:
    frame = load_data(RAW_PATH)
    positions = list(range(len(frame)))
    train_positions, test_positions = train_test_split(
        positions,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=frame[TARGET_COLUMN],
    )
    target = frame[TARGET_COLUMN]
    manifest = {
        "source_file": RAW_PATH.name,
        "target": TARGET_COLUMN,
        "feature_columns": feature_columns(list(frame.columns)),
        "test_size": TEST_SIZE,
        "random_state": RANDOM_STATE,
        "stratified": True,
        "train_positions": sorted(int(x) for x in train_positions),
        "test_positions": sorted(int(x) for x in test_positions),
        "train_target_counts": {str(k): int(v) for k, v in target.iloc[train_positions].value_counts().items()},
        "test_target_counts": {str(k): int(v) for k, v in target.iloc[test_positions].value_counts().items()},
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    result = create_split_manifest()
    print(f"Split создан: train={len(result['train_positions'])}, test={len(result['test_positions'])}")
    print(f"Манифест: {OUTPUT_PATH}")
