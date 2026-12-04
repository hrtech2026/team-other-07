"""Обучить базовые модели для ретроспективной метки Attrition.

Все преобразования находятся внутри sklearn Pipeline. Train используется для
5-fold CV и обучения; test оценивается один раз с фиксированным порогом 0.5.
Результат не является прогнозом увольнения на заданном горизонте.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    make_scorer,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.data.eda import RAW_PATH, load_data
from src.features.feature_config import TARGET_COLUMN


ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = ROOT / "data" / "processed" / "split_manifest.json"
REPORT_DIR = ROOT / "reports"
MODEL_DIR = ROOT / "models"
RANDOM_STATE = 42
THRESHOLD = 0.5
CV_FOLDS = 5


def load_split(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame, pd.Series, dict[str, Any]]:
    """Загрузить зафиксированные позиции train/test и проверить манифест."""
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(
            f"Не найден {MANIFEST_PATH}. Сначала выполните python -m src.data.split_data"
        )
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if manifest.get("source_file") != RAW_PATH.name:
        raise ValueError("Манифест относится к другому исходному CSV")
    if manifest.get("target") != TARGET_COLUMN:
        raise ValueError("Целевая переменная в манифесте отличается от настройки проекта")

    feature_columns = manifest.get("feature_columns", [])
    if not feature_columns or any(column not in frame.columns for column in feature_columns):
        raise ValueError("Список признаков в манифесте пуст или не совпадает с CSV")
    train_positions = manifest.get("train_positions", [])
    test_positions = manifest.get("test_positions", [])
    all_positions = train_positions + test_positions
    if (
        len(all_positions) != len(frame)
        or len(set(all_positions)) != len(frame)
        or min(all_positions, default=-1) < 0
        or max(all_positions, default=len(frame)) >= len(frame)
    ):
        raise ValueError("Позиции train/test не образуют непересекающееся разбиение CSV")

    train = frame.iloc[train_positions]
    test = frame.iloc[test_positions]
    X_train = train.loc[:, feature_columns].copy()
    X_test = test.loc[:, feature_columns].copy()
    y_train = train[TARGET_COLUMN].eq("Yes").astype("int8")
    y_test = test[TARGET_COLUMN].eq("Yes").astype("int8")
    if y_train.nunique() != 2 or y_test.nunique() != 2:
        raise ValueError("В train и test должны присутствовать оба значения целевой метки")
    return X_train, y_train, X_test, y_test, manifest


def make_preprocessor(X: pd.DataFrame, *, scale_numeric: bool) -> ColumnTransformer:
    """Создать обработку числовых и категориальных признаков внутри Pipeline."""
    numeric = X.select_dtypes(include=["number"]).columns.tolist()
    categorical = X.select_dtypes(exclude=["number"]).columns.tolist()
    numeric_steps: list[tuple[str, Any]] = [("imputer", SimpleImputer(strategy="median"))]
    if scale_numeric:
        numeric_steps.append(("scaler", StandardScaler()))
    return ColumnTransformer(
        transformers=[
            ("numeric", Pipeline(numeric_steps), numeric),
            (
                "categorical",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("onehot", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                categorical,
            ),
        ],
        remainder="drop",
    )


def build_models(X: pd.DataFrame) -> dict[str, Pipeline]:
    """Вернуть фиксированные baseline-модели без подбора по test."""
    return {
        "logistic_regression": Pipeline(
            [
                ("preprocessor", make_preprocessor(X, scale_numeric=True)),
                (
                    "classifier",
                    LogisticRegression(
                        class_weight="balanced",
                        max_iter=3000,
                        random_state=RANDOM_STATE,
                    ),
                ),
            ]
        ),
        "random_forest": Pipeline(
            [
                ("preprocessor", make_preprocessor(X, scale_numeric=False)),
                (
                    "classifier",
                    RandomForestClassifier(
                        n_estimators=400,
                        min_samples_leaf=2,
                        class_weight="balanced_subsample",
                        n_jobs=-1,
                        random_state=RANDOM_STATE,
                    ),
                ),
            ]
        ),
        "majority_baseline": Pipeline(
            [
                ("preprocessor", make_preprocessor(X, scale_numeric=False)),
                ("classifier", DummyClassifier(strategy="most_frequent")),
            ]
        ),
    }


def evaluate(y_true: pd.Series, probabilities: np.ndarray) -> dict[str, Any]:
    """Рассчитать метрики при заранее фиксированном пороге 0.5."""
    predictions = (probabilities >= THRESHOLD).astype("int8")
    tn, fp, fn, tp = confusion_matrix(y_true, predictions, labels=[0, 1]).ravel()
    return {
        "threshold": THRESHOLD,
        "accuracy": float(accuracy_score(y_true, predictions)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, predictions)),
        "roc_auc": float(roc_auc_score(y_true, probabilities)),
        "average_precision": float(average_precision_score(y_true, probabilities)),
        "precision": float(precision_score(y_true, predictions, zero_division=0)),
        "recall": float(recall_score(y_true, predictions, zero_division=0)),
        "f1": float(f1_score(y_true, predictions, zero_division=0)),
        "brier_score": float(brier_score_loss(y_true, probabilities)),
        "log_loss": float(log_loss(y_true, probabilities, labels=[0, 1])),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def cross_validate_model(model: Pipeline, X: pd.DataFrame, y: pd.Series) -> dict[str, dict[str, float]]:
    """Оценить разброс метрик на train без обращения к test."""
    cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)
    scores = cross_validate(
        model,
        X,
        y,
        cv=cv,
        scoring={
            "average_precision": "average_precision",
            "roc_auc": "roc_auc",
            "balanced_accuracy": "balanced_accuracy",
            "precision": make_scorer(precision_score, zero_division=0),
            "recall": "recall",
            "f1": make_scorer(f1_score, zero_division=0),
        },
        n_jobs=1,
        error_score="raise",
    )
    result = {}
    for metric in ("average_precision", "roc_auc", "balanced_accuracy", "precision", "recall", "f1"):
        values = scores[f"test_{metric}"]
        result[metric] = {
            "mean": float(np.mean(values)),
            "std": float(np.std(values, ddof=1)),
            "folds": [float(value) for value in values],
        }
    return result


def run_experiment() -> dict[str, Any]:
    frame = load_data(RAW_PATH)
    X_train, y_train, X_test, y_test, manifest = load_split(frame)
    results: dict[str, Any] = {}
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    for name, model in build_models(X_train).items():
        cv_metrics = cross_validate_model(model, X_train, y_train)
        model.fit(X_train, y_train)
        probabilities = model.predict_proba(X_test)[:, 1]
        test_metrics = evaluate(y_test, probabilities)
        results[name] = {
            "cv_train": cv_metrics,
            "test": test_metrics,
        }
        if name != "majority_baseline":
            artifact_path = MODEL_DIR / f"{name}.joblib"
            joblib.dump(model, artifact_path)
            results[name]["artifact"] = artifact_path.relative_to(ROOT).as_posix()

    source_sha256 = hashlib.sha256(RAW_PATH.read_bytes()).hexdigest()
    summary = {
        "task": "ретроспективная классификация исторической метки Attrition",
        "source_file": RAW_PATH.name,
        "source_sha256": source_sha256,
        "source_rows": int(len(frame)),
        "target": TARGET_COLUMN,
        "target_counts": {str(k): int(v) for k, v in frame[TARGET_COLUMN].value_counts().items()},
        "features": manifest["feature_columns"],
        "excluded_sensitive_candidates": ["Age", "Gender", "MaritalStatus"],
        "split": {
            "train_rows": int(len(X_train)),
            "test_rows": int(len(X_test)),
            "random_state": manifest["random_state"],
            "test_size": manifest["test_size"],
            "stratified": manifest["stratified"],
        },
        "method": {
            "cv": f"{CV_FOLDS}-fold stratified CV on train only",
            "test_used_for_tuning": False,
            "classification_threshold": THRESHOLD,
            "threshold_tuned": False,
            "positive_class": "Yes",
            "models": {
                "logistic_regression": "balanced LogisticRegression, max_iter=3000",
                "random_forest": "400 trees, min_samples_leaf=2, balanced_subsample",
                "majority_baseline": "DummyClassifier(most_frequent)",
            },
        },
        "results": results,
        "limitations": [
            "Учебный синтетический срез IBM; переносимость на конкретную компанию не проверена.",
            "Нет временных меток и даты события; результат не является прогнозом на заданный будущий горизонт.",
            "Внутренняя проверка на одном test split; положительных примеров в test мало.",
            "Порог 0.5 задан заранее и не оптимизировался; class_weight может влиять на калибровку вероятностей.",
            "Метрики и связи признаков не доказывают причинность и не предназначены для кадровых решений.",
        ],
        "sklearn_version": sklearn.__version__,
    }
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORT_DIR / "model_baseline_results.json"
    report_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown_path = REPORT_DIR / "model_baseline_results.md"
    markdown_path.write_text(render_markdown(summary), encoding="utf-8")
    return summary


def render_markdown(summary: dict[str, Any]) -> str:
    """Сформировать краткий отчёт для чтения человеком."""
    names = {
        "logistic_regression": "Логистическая регрессия",
        "random_forest": "Случайный лес",
        "majority_baseline": "Baseline: всегда No",
    }
    lines = [
        "# Первые результаты ML-эксперимента",
        "",
        "> Учебная ретроспективная классификация исторической метки IBM `Attrition`; это не прогноз увольнения на заданный будущий срок.",
        "",
        "## Данные и методика",
        "",
        f"- Исходный файл: `{summary['source_file']}` ({summary['source_rows']} строк); SHA-256: `{summary['source_sha256']}`.",
        f"- Цель: `{summary['target']}`; положительный класс — `Yes`.",
        f"- Признаков: {len(summary['features'])}; `Age`, `Gender`, `MaritalStatus`, ID и константы исключены.",
        f"- Разбиение: train {summary['split']['train_rows']}, test {summary['split']['test_rows']}; стратифицированное, seed {summary['split']['random_state']}.",
        f"- Сравнение: {CV_FOLDS}-fold stratified CV только на train; test не использовался для подбора.",
        f"- Для precision/recall/F1 использован фиксированный порог вероятности {THRESHOLD:.1f}; порог не подбирался.",
        "- One-hot encoding и импутация находятся внутри `Pipeline`; числовые признаки логистической регрессии масштабируются.",
        "",
        "## Кросс-валидация на train",
        "",
        "| Модель | Average Precision (среднее ± SD) | ROC-AUC (среднее ± SD) | Recall при 0.5 | Precision при 0.5 |",
        "|---|---:|---:|---:|---:|",
    ]
    for key in names:
        cv = summary["results"][key]["cv_train"]
        ap = cv["average_precision"]
        roc = cv["roc_auc"]
        recall = cv["recall"]
        precision = cv["precision"]
        lines.append(
            f"| {names[key]} | {ap['mean']:.3f} ± {ap['std']:.3f} | {roc['mean']:.3f} ± {roc['std']:.3f} | {recall['mean']:.3f} | {precision['mean']:.3f} |"
        )
    lines += [
        "",
        "## Итоговая оценка на test",
        "",
        "| Модель | Average Precision | ROC-AUC | Balanced accuracy | Precision | Recall | F1 | Brier score | TN / FP / FN / TP |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key in names:
        test = summary["results"][key]["test"]
        cm = test["confusion_matrix"]
        lines.append(
            f"| {names[key]} | {test['average_precision']:.3f} | {test['roc_auc']:.3f} | {test['balanced_accuracy']:.3f} | {test['precision']:.3f} | {test['recall']:.3f} | {test['f1']:.3f} | {test['brier_score']:.3f} | {cm['tn']} / {cm['fp']} / {cm['fn']} / {cm['tp']} |"
        )
    lr = summary["results"]["logistic_regression"]["test"]
    rf = summary["results"]["random_forest"]["test"]
    lines += [
        "",
        "## Интерпретация",
        "",
        f"- На этом test split логистическая регрессия нашла {lr['confusion_matrix']['tp']} из {lr['confusion_matrix']['tp'] + lr['confusion_matrix']['fn']} случаев `Yes` (recall {lr['recall']:.1%}); из предсказанных `Yes` верны {lr['precision']:.1%} (precision).",
        f"- Случайный лес отметил меньше записей как `Yes`: precision {rf['precision']:.1%}, recall {rf['recall']:.1%}. Это другой компромисс ошибок при том же пороге, а не свидетельство превосходства одной модели во всех задачах.",
        "- Baseline показывает, почему обычной Accuracy недостаточно: предсказание только `No` даёт высокую долю правильных ответов из-за дисбаланса и при этом находит 0 случаев `Yes`.",
        "- Порог 0.5 и вероятности не калибровались. Brier score — вспомогательная оценка вероятностей; для логистической регрессии он не лучше простого baseline, поэтому её оценки нельзя считать готовыми вероятностями риска.",
        "- Средние CV-оценки рассчитаны на train; разброс между пятью фолдами показывает нестабильность при небольшом числе положительных примеров.",
        "",
        "## Ограничения",
        "",
        "- IBM — учебный синтетический срез, не репрезентативная выборка сотрудников конкретной компании.",
        "- Нет временных меток и даты увольнения: нельзя проверить, что каждый признак был известен до события; нельзя заявлять прогноз на 90 дней.",
        "- В test всего 47 случаев `Yes`; метрики на одном разбиении имеют заметную неопределённость и требуют осторожной интерпретации.",
        "- Модельные связи не доказывают причинность; результат только для учебного исследования, не для автоматических кадровых решений.",
        "",
        "Метрики и сохранённые модели: `model_baseline_results.json` и `models/*.joblib`.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    experiment = run_experiment()
    for name, result in experiment["results"].items():
        test = result["test"]
        print(
            f"{name}: AP={test['average_precision']:.3f}, ROC-AUC={test['roc_auc']:.3f}, "
            f"recall={test['recall']:.3f}, precision={test['precision']:.3f}, "
            f"F1={test['f1']:.3f}, confusion={test['confusion_matrix']}"
        )
    print(f"Отчёт: {REPORT_DIR / 'model_baseline_results.json'}")
