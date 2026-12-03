"""Анализ исходных признаков и ошибок на валидационных фолдах train."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.inspection import permutation_importance
from sklearn.model_selection import StratifiedKFold

from src.data.eda import RAW_PATH, load_data
from src.features.feature_config import TARGET_COLUMN, feature_columns
from src.models.train_baselines import MANIFEST_PATH, RANDOM_STATE, build_models


ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports"
THRESHOLD = 0.5  # диагностическое значение, не согласованный рабочий порог
FOLDS = 5
REPEATS = 2
MIN_GROUP = 30


def get_train():
    frame = load_data(RAW_PATH)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    positions = manifest["train_positions"]
    features = manifest["feature_columns"]
    if manifest["source_file"] != RAW_PATH.name or manifest["target"] != TARGET_COLUMN:
        raise ValueError("Манифест не относится к исходному набору")
    if features != feature_columns(list(frame.columns)):
        raise ValueError("Список признаков манифеста не соответствует конфигурации")
    if len(set(positions)) != len(positions) or min(positions) < 0 or max(positions) >= len(frame):
        raise ValueError("Некорректные позиции обучающей выборки")
    train = frame.iloc[positions]
    return train[features].reset_index(drop=True), train[TARGET_COLUMN].eq("Yes").astype(int).reset_index(drop=True)


def group_errors(X: pd.DataFrame, y: pd.Series, prediction: np.ndarray) -> list[dict]:
    """Заранее заданные описательные срезы; группы меньше 30 не показываются."""
    groups = {
        "OverTime": X["OverTime"].astype(str),
        "JobSatisfaction": X["JobSatisfaction"].astype(str),
        "YearsAtCompany": pd.cut(X["YearsAtCompany"], [-1, 2, 5, 10, float("inf")], labels=["0–2", "3–5", "6–10", "11+"]).astype(str),
    }
    result = []
    for feature, values in groups.items():
        for value in sorted(values.unique()):
            mask = values.eq(value).to_numpy()
            count = int(mask.sum())
            if count < MIN_GROUP:
                continue
            actual = y.to_numpy()[mask]
            predicted = prediction[mask]
            positives, negatives = int(actual.sum()), int((1 - actual).sum())
            fp = int(((actual == 0) & (predicted == 1)).sum())
            fn = int(((actual == 1) & (predicted == 0)).sum())
            result.append({"feature": feature, "group": value, "n": count,
                           "positives": positives, "negatives": negatives,
                           "fp": fp, "fn": fn,
                           "fpr": fp / negatives if negatives >= MIN_GROUP else None,
                           "fnr": fn / positives if positives >= MIN_GROUP else None})
    return result


def run_analysis() -> dict:
    X, y = get_train()
    splitter = StratifiedKFold(n_splits=FOLDS, shuffle=True, random_state=RANDOM_STATE)
    output = {}
    for name in ("logistic_regression", "random_forest"):
        print(f"Анализ {name}...", flush=True)
        model = build_models(X)[name]
        oof = np.full(len(X), np.nan)
        importances = []
        for fold, (fit_idx, val_idx) in enumerate(splitter.split(X, y), start=1):
            fitted = clone(model).fit(X.iloc[fit_idx], y.iloc[fit_idx])
            validation, target = X.iloc[val_idx], y.iloc[val_idx]
            oof[val_idx] = fitted.predict_proba(validation)[:, 1]
            importance = permutation_importance(
                fitted, validation, target, scoring="average_precision", n_repeats=REPEATS,
                random_state=RANDOM_STATE + fold, n_jobs=1,
            )
            importances.append(importance.importances_mean)
            print(f"  фолд {fold}/{FOLDS} готов", flush=True)
        matrix = np.asarray(importances)
        rows = [{"feature": feature, "mean_ap_decrease": float(matrix[:, i].mean()),
                 "fold_sd": float(matrix[:, i].std(ddof=1)),
                 "fold_values": [float(v) for v in matrix[:, i]]}
                for i, feature in enumerate(X.columns)]
        rows.sort(key=lambda row: row["mean_ap_decrease"], reverse=True)
        predictions = (oof >= THRESHOLD).astype(int)
        output[name] = {"permutation_importance": rows, "errors_by_group": group_errors(X, y, predictions),
                        "oof_counts": {"tp": int(((y == 1) & (predictions == 1)).sum()),
                                       "fn": int(((y == 1) & (predictions == 0)).sum()),
                                       "fp": int(((y == 0) & (predictions == 1)).sum()),
                                       "tn": int(((y == 0) & (predictions == 0)).sum())}}
    return {"train_rows": len(X), "train_positive": int(y.sum()), "threshold": THRESHOLD,
            "folds": FOLDS, "permutation_repeats_per_fold": REPEATS, "seed": RANDOM_STATE,
            "models": output}


def render(result: dict) -> str:
    titles = {"logistic_regression": "Логистическая регрессия", "random_forest": "Случайный лес"}
    lines = ["# Признаки и ошибки моделей: анализ train OOF", "",
             "Анализ использует только обучающую часть: 5 стратифицированных фолдов. "
             "Для каждого фолда модель обучена на остальных четырёх и оценена на отложенном фолде. "
             "Test в этом анализе не оценивается.", "",
             "Перестановочная важность показывает среднее снижение Average Precision при перемешивании "
             "одного исходного признака внутри валидационного фолда (2 перестановки на фолд). "
             "Большее снижение означает большую зависимость качества этой модели от признака; "
             "отрицательное значение возможно из-за шума. ± — стандартное отклонение между фолдами, "
             "не доверительный интервал. Коррелирующие признаки могут делить важность.", ""]
    for key, title in titles.items():
        data = result["models"][key]
        c = data["oof_counts"]
        lines += [f"## {title}", "", "### Важность признаков", "",
                  "| Признак | Снижение AP, среднее ± SD |", "|---|---:|"]
        for row in data["permutation_importance"]:
            lines.append(f"| {row['feature']} | {row['mean_ap_decrease']:.4f} ± {row['fold_sd']:.4f} |")
        lines += ["", f"### Ошибки при пороге {THRESHOLD}", "",
                  f"Всего: TP={c['tp']}, FN={c['fn']}, FP={c['fp']}, TN={c['tn']}. "
                  "Порог 0.5 используется только для сравнения и не утверждён как рабочий.", "",
                  "| Признак | Группа | N | Yes | No | FN | FN / Yes | FP | FP / No |",
                  "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
        for row in data["errors_by_group"]:
            fnr = f"{row['fnr']:.1%}" if row["fnr"] is not None else "мало Yes"
            fpr = f"{row['fpr']:.1%}" if row["fpr"] is not None else "мало No"
            lines.append(f"| {row['feature']} | {row['group']} | {row['n']} | {row['positives']} | {row['negatives']} | {row['fn']} | {fnr} | {row['fp']} | {fpr} |")
        lines.append("")
    lines += ["## Как читать результаты", "",
              "- FP — историческое No, отмеченное как Yes; FN — историческое Yes, отмеченное как No. "
              "Доли FN и FP считаются среди фактических Yes и No соответствующей группы.",
              "- Срезы сверхурочной работы, удовлетворённости и стажа выбраны до расчёта. "
              "Группы с N < 30 скрыты; доли при числе объектов класса меньше 30 не показываются. "
              "Остальные доли тоже неопределённы и не установляют причины ошибок.",
              "- Данные синтетические, время измерения признаков неизвестно. Важность не доказывает причинность "
              "и не объясняет достоверно конкретного человека; результаты не применимы для кадровых решений.",
              "- Это исследовательские результаты одного разбиения train. Итоговые test-метрики уже были опубликованы "
              "для первоначальных моделей; после изменений модели потребуется новая независимая оценка.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    result = run_analysis()
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "model_features_errors.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (REPORTS / "model_features_errors.md").write_text(render(result), encoding="utf-8")
    print("Отчёт:", REPORTS / "model_features_errors.md", flush=True)
