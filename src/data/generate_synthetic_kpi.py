"""Создание демонстрационной, не связанной с Attrition истории KPI."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.eda import RAW_PATH, load_data


ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "data" / "synthetic"
OUTPUT_PATH = OUTPUT_DIR / "demo_kpi_history.csv"
METADATA_PATH = OUTPUT_DIR / "demo_kpi_metadata.json"
SEED = 20261111
MONTHS = 6


def generate_history(source: pd.DataFrame, seed: int = SEED, months: int = MONTHS) -> pd.DataFrame:
    """Сгенерировать независимые от целевого класса KPI-точки для UI."""
    if months < 2:
        raise ValueError("Для расчёта изменения KPI нужно не менее двух месяцев")
    if "EmployeeNumber" not in source:
        raise ValueError("В исходных данных отсутствует EmployeeNumber")

    rng = np.random.default_rng(seed)
    month_index = pd.period_range("2026-01", periods=months, freq="M")
    records: list[dict] = []

    # Генерация использует только количество записей и технические ID; Attrition
    # и другие признаки сотрудников в расчётах не участвуют.
    for employee_id in source["EmployeeNumber"].astype(int).tolist():
        plan = float(rng.integers(80, 121))
        baseline = float(rng.normal(96, 8))
        trend = float(rng.normal(0, 1.2))
        noise = rng.normal(0, 4, size=months)
        completion = np.clip(baseline + trend * np.arange(months) + noise, 55, 125)
        fact = plan * completion / 100
        changes = np.r_[np.nan, np.diff(completion)]
        volatility = float(np.std(completion, ddof=1))

        for idx, period in enumerate(month_index):
            records.append(
                {
                    "employee_id": employee_id,
                    "report_month": str(period),
                    "kpi_plan": round(plan, 2),
                    "kpi_fact": round(float(fact[idx]), 2),
                    "kpi_completion_pct": round(float(completion[idx]), 2),
                    "kpi_change_pct": None if np.isnan(changes[idx]) else round(float(changes[idx]), 2),
                    "kpi_volatility": round(volatility, 2),
                }
            )
    return pd.DataFrame.from_records(records)


def run_generation() -> pd.DataFrame:
    source = load_data(RAW_PATH)
    history = generate_history(source)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    history.to_csv(OUTPUT_PATH, index=False)
    metadata = {
        "dataset_name": "Synthetic demonstration KPI history",
        "source": "Generated locally with NumPy; no observed KPI source exists in IBM dataset",
        "seed": SEED,
        "months": MONTHS,
        "employee_count": int(source["EmployeeNumber"].nunique()),
        "rows": int(len(history)),
        "period_start": str(history["report_month"].min()),
        "period_end": str(history["report_month"].max()),
        "join_key": "employee_id equals IBM EmployeeNumber solely to display a demo series on a profile",
        "target_used": False,
        "model_training_allowed": False,
        "disclaimer": "All values are synthetic and randomly generated; they do not represent observed employee performance and are not evidence of attrition prediction.",
    }
    METADATA_PATH.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return history


if __name__ == "__main__":
    data = run_generation()
    print(f"Синтетическая история создана: {len(data)} записей для {data['employee_id'].nunique()} профилей")
    print(f"Файл: {OUTPUT_PATH}")
