"""Пороговый анализ и диагностика калибровки только по train OOF-прогнозам."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from src.data.eda import RAW_PATH, load_data
from src.features.feature_config import TARGET_COLUMN
from src.models.train_baselines import MANIFEST_PATH, RANDOM_STATE, build_models


ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = ROOT / "reports"
THRESHOLDS = (0.2, 0.3, 0.4, 0.5, 0.6, 0.7)
CALIBRATION_BINS = 5


def threshold_table(y_true: pd.Series, probabilities: np.ndarray) -> list[dict[str, Any]]:
    rows = []
    for threshold in THRESHOLDS:
        predicted = (probabilities >= threshold).astype("int8")
        tn, fp, fn, tp = confusion_matrix(y_true, predicted, labels=[0, 1]).ravel()
        rows.append(
            {
                "threshold": threshold,
                "precision": float(precision_score(y_true, predicted, zero_division=0)),
                "recall": float(recall_score(y_true, predicted, zero_division=0)),
                "f1": float(f1_score(y_true, predicted, zero_division=0)),
                "false_positives": int(fp),
                "false_negatives": int(fn),
                "true_positives": int(tp),
                "true_negatives": int(tn),
                "flagged_count": int(predicted.sum()),
            }
        )
    return rows


def calibration_summary(y_true: pd.Series, probabilities: np.ndarray) -> dict[str, Any]:
    bins = pd.qcut(pd.Series(probabilities), q=CALIBRATION_BINS, labels=False, duplicates="drop")
    table = pd.DataFrame(
        {"bin": bins, "actual": y_true.to_numpy(), "probability": probabilities}
    ).groupby("bin", observed=True).agg(
        count=("actual", "size"),
        observed_rate=("actual", "mean"),
        mean_probability=("probability", "mean"),
        min_probability=("probability", "min"),
        max_probability=("probability", "max"),
    )
    rows = [
        {
            "bin": int(index) + 1,
            "count": int(row["count"]),
            "observed_rate": float(row["observed_rate"]),
            "mean_probability": float(row["mean_probability"]),
            "min_probability": float(row["min_probability"]),
            "max_probability": float(row["max_probability"]),
        }
        for index, row in table.iterrows()
    ]
    ece = sum(
        row["count"] / len(y_true) * abs(row["observed_rate"] - row["mean_probability"])
        for row in rows
    )
    return {
        "brier_score": float(brier_score_loss(y_true, probabilities)),
        "log_loss": float(log_loss(y_true, probabilities, labels=[0, 1])),
        "expected_calibration_error_5_bins": float(ece),
        "bins": rows,
    }


def build_diagnostics() -> dict[str, Any]:
    frame = load_data(RAW_PATH)
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(
            f"Не найден {MANIFEST_PATH}. Сначала выполните python -m src.data.split_data"
        )
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    feature_columns = manifest.get("feature_columns", [])
    train_positions = manifest.get("train_positions", [])
    if manifest.get("source_file") != RAW_PATH.name or manifest.get("target") != TARGET_COLUMN:
        raise ValueError("Манифест не относится к текущему CSV и целевой переменной")
    if not feature_columns or any(column not in frame.columns for column in feature_columns):
        raise ValueError("Список признаков в манифесте пуст или не совпадает с CSV")
    if (
        len(train_positions) == 0
        or len(set(train_positions)) != len(train_positions)
        or min(train_positions) < 0
        or max(train_positions) >= len(frame)
    ):
        raise ValueError("Позиции train в манифесте некорректны")
    train = frame.iloc[train_positions]
    X_train = train.loc[:, feature_columns].copy()
    y_train = train[TARGET_COLUMN].eq("Yes").astype("int8")
    if y_train.nunique() != 2:
        raise ValueError("В train должны присутствовать оба значения целевой метки")
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    models = build_models(X_train)
    result: dict[str, Any] = {}

    for name in ("logistic_regression", "random_forest"):
        probabilities = cross_val_predict(
            models[name], X_train, y_train, cv=cv, method="predict_proba", n_jobs=1
        )[:, 1]
        result[name] = {
            "oof_average_precision": float(average_precision_score(y_train, probabilities)),
            "oof_roc_auc": float(roc_auc_score(y_train, probabilities)),
            "threshold_sensitivity": threshold_table(y_train, probabilities),
            "calibration": calibration_summary(y_train, probabilities),
        }

    return {
        "data_split": "train only; out-of-fold probabilities from 5-fold stratified CV",
        "train_rows": int(len(X_train)),
        "train_positive_count": int(y_train.sum()),
        "random_state": manifest["random_state"],
        "thresholds": list(THRESHOLDS),
        "threshold_selection": "none; table is descriptive, no threshold was selected",
        "models": result,
        "limitations": [
            "Thresholds are compared on OOF predictions from the same training sample; the table is diagnostic, not an unbiased estimate after threshold selection.",
            "No costs for false positives and false negatives were provided, so no operating threshold is chosen.",
            "Calibration summaries are exploratory on a small synthetic dataset and do not establish reliable real-world probabilities.",
            "The held-out test set is not scored by this analysis.",
        ],
    }


def render_report(result: dict[str, Any]) -> str:
    names = {
        "logistic_regression": "Логистическая регрессия",
        "random_forest": "Случайный лес",
    }
    lines = [
        "# Пороговый анализ и калибровка: train OOF",
        "",
        "> Расчёты выполнены по out-of-fold прогнозам 5-fold CV только на train. Test не оценивался повторно и не использовался для подбора.",
        "",
        f"Train: {result['train_rows']} строк, класс Yes: {result['train_positive_count']}. Порог не выбирается: нет согласованных стоимостей ошибок.",
        "",
    ]
    for key, title in names.items():
        model = result["models"][key]
        lines += [
            f"## {title}",
            "",
            f"OOF Average Precision: {model['oof_average_precision']:.3f}; OOF ROC-AUC: {model['oof_roc_auc']:.3f}.",
            "",
            "| Порог | Precision | Recall | F1 | FP | FN | Отмечено |",
            "|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for row in model["threshold_sensitivity"]:
            lines.append(
                f"| {row['threshold']:.1f} | {row['precision']:.3f} | {row['recall']:.3f} | "
                f"{row['f1']:.3f} | {row['false_positives']} | {row['false_negatives']} | "
                f"{row['flagged_count']} |"
            )
        calibration = model["calibration"]
        lines += [
            "",
            f"Brier: {calibration['brier_score']:.3f}; log loss: {calibration['log_loss']:.3f}; "
            f"ECE (5 квантильных корзин): {calibration['expected_calibration_error_5_bins']:.3f}.",
            "",
            "| Корзина | N | Средняя оценка | Наблюдаемая доля Yes |",
            "|---:|---:|---:|---:|",
        ]
        for row in calibration["bins"]:
            lines.append(
                f"| {row['bin']} | {row['count']} | {row['mean_probability']:.3f} | "
                f"{row['observed_rate']:.3f} |"
            )
        lines.append("")

    lines += [
        "## Вывод",
        "",
        "- При снижении порога модель помечает больше записей: обычно растут recall и число ложных срабатываний; при повышении — уменьшается очередь на проверку, но растут пропуски.",
        "- Без позиции преподавателя или заказчика о допустимом числе ложных срабатываний и пропусков нельзя обоснованно выбрать рабочий порог.",
        "- Вероятности показывают признаки некалиброванности. Калибровку, если она понадобится, следует обучать только внутри CV на train, а не на test.",
        "- Результат относится к исторической метке учебного синтетического набора, не является прогнозом на заданный будущий срок и не предназначен для кадровых решений.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    diagnostics = build_diagnostics()
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = REPORT_DIR / "model_train_oof_diagnostics.json"
    md_path = REPORT_DIR / "model_train_oof_diagnostics.md"
    json_path.write_text(json.dumps(diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(render_report(diagnostics), encoding="utf-8")
    for name, result in diagnostics["models"].items():
        at_05 = next(row for row in result["threshold_sensitivity"] if row["threshold"] == 0.5)
        cal = result["calibration"]
        print(
            f"{name}: OOF AP={result['oof_average_precision']:.3f}, "
            f"precision@0.5={at_05['precision']:.3f}, recall@0.5={at_05['recall']:.3f}; "
            f"Brier={cal['brier_score']:.3f}, ECE={cal['expected_calibration_error_5_bins']:.3f}"
        )
    print(f"Отчёт: {md_path}")
