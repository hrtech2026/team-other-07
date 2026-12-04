"""Воспроизводимая первичная проверка и EDA IBM HR CSV."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

from src.features.feature_config import feature_columns


ROOT = Path(__file__).resolve().parents[2]
RAW_PATH = ROOT / "data" / "raw" / "WA_Fn-UseC_-HR-Employee-Attrition.csv"
PROCESSED_DIR = ROOT / "data" / "processed"
REPORT_DIR = ROOT / "reports"
TARGET = "Attrition"
IDENTIFIERS = ["EmployeeNumber"]
CONSTANT_COLUMNS = ["EmployeeCount", "Over18", "StandardHours"]
SENSITIVE_CANDIDATES = ["Age", "Gender", "MaritalStatus"]
EXPECTED_COLUMNS = {
    "Age", "Attrition", "BusinessTravel", "DailyRate", "Department",
    "DistanceFromHome", "Education", "EducationField", "EmployeeCount",
    "EmployeeNumber", "EnvironmentSatisfaction", "Gender", "HourlyRate",
    "JobInvolvement", "JobLevel", "JobRole", "JobSatisfaction",
    "MaritalStatus", "MonthlyIncome", "MonthlyRate", "NumCompaniesWorked",
    "Over18", "OverTime", "PercentSalaryHike", "PerformanceRating",
    "RelationshipSatisfaction", "StandardHours", "StockOptionLevel",
    "TotalWorkingYears", "TrainingTimesLastYear", "WorkLifeBalance",
    "YearsAtCompany", "YearsInCurrentRole", "YearsSinceLastPromotion",
    "YearsWithCurrManager",
}
ORDINAL_1_TO_4 = [
    "EnvironmentSatisfaction", "JobInvolvement", "JobSatisfaction",
    "RelationshipSatisfaction", "WorkLifeBalance",
]


def load_data(path: Path = RAW_PATH) -> pd.DataFrame:
    """Загрузить CSV и проверить минимально необходимую схему."""
    if not path.exists():
        raise FileNotFoundError(f"Не найден исходный CSV: {path}")
    frame = pd.read_csv(path)
    missing = EXPECTED_COLUMNS - set(frame.columns)
    extra = set(frame.columns) - EXPECTED_COLUMNS
    if missing or extra:
        raise ValueError(
            f"Схема CSV отличается от ожидаемой. Нет полей: {sorted(missing)}; "
            f"лишние поля: {sorted(extra)}"
        )
    if TARGET not in frame or not set(frame[TARGET].dropna().unique()) <= {"Yes", "No"}:
        raise ValueError("Поле Attrition должно содержать значения Yes/No")
    if frame[TARGET].isna().any():
        raise ValueError("В целевой колонке Attrition обнаружены пропуски")
    return frame


def validate_domains(frame: pd.DataFrame) -> dict[str, int]:
    """Проверить шкалы и логические соотношения стажа в наборе."""
    return {
        "age_below_18": int((frame["Age"] < 18).sum()),
        "education_outside_1_5": int((~frame["Education"].between(1, 5)).sum()),
        "ordinal_scale_outside_1_4": int(
            sum((~frame[column].between(1, 4)).sum() for column in ORDINAL_1_TO_4)
        ),
        "job_level_outside_1_5": int((~frame["JobLevel"].between(1, 5)).sum()),
        "performance_rating_outside_3_4": int((~frame["PerformanceRating"].between(3, 4)).sum()),
        "negative_values": int((frame.select_dtypes(include="number") < 0).sum().sum()),
        "role_tenure_exceeds_company": int((frame["YearsInCurrentRole"] > frame["YearsAtCompany"]).sum()),
        "manager_tenure_exceeds_company": int((frame["YearsWithCurrManager"] > frame["YearsAtCompany"]).sum()),
        "promotion_tenure_exceeds_company": int((frame["YearsSinceLastPromotion"] > frame["YearsAtCompany"]).sum()),
    }


def build_summary(frame: pd.DataFrame, source_path: Path = RAW_PATH) -> dict:
    """Сформировать сериализуемое резюме качества и распределений."""
    numeric = frame.select_dtypes(include="number")
    categorical = frame.select_dtypes(exclude="number")
    class_counts = frame[TARGET].value_counts(dropna=False)
    return {
        "source_file": source_path.name,
        "source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
        "rows": int(frame.shape[0]),
        "columns": int(frame.shape[1]),
        "column_names": list(frame.columns),
        "dtypes": {name: str(dtype) for name, dtype in frame.dtypes.items()},
        "missing_by_column": {k: int(v) for k, v in frame.isna().sum().items()},
        "missing_cells": int(frame.isna().sum().sum()),
        "duplicate_rows": int(frame.duplicated().sum()),
        "target_counts": {str(k): int(v) for k, v in class_counts.items()},
        "target_percent": {str(k): round(float(v / len(frame) * 100), 2) for k, v in class_counts.items()},
        "numeric_summary": numeric.describe().round(3).to_dict(),
        "numeric_ranges": {
            k: {"min": int(frame[k].min()), "max": int(frame[k].max()), "unique": int(frame[k].nunique())}
            for k in numeric.columns
        },
        "categorical_cardinality": {k: int(categorical[k].nunique(dropna=False)) for k in categorical},
        "categorical_top_values": {
            k: {str(a): int(b) for a, b in categorical[k].value_counts(dropna=False).head(10).items()}
            for k in categorical
        },
        "constant_columns": [k for k in frame.columns if frame[k].nunique(dropna=False) <= 1],
        "identifier_unique": {k: int(frame[k].nunique(dropna=False)) for k in IDENTIFIERS},
        "domain_violations": validate_domains(frame),
        "model_candidate_features": feature_columns(list(frame.columns)),
        "attrition_rate_by_category": {
            col: {
                str(value): {"count": int(len(group)), "yes": int((group[TARGET] == "Yes").sum()),
                             "rate_pct": round(float((group[TARGET] == "Yes").mean() * 100), 2)}
                for value, group in frame.groupby(col, dropna=False)
                if len(group) >= 30
            }
            for col in categorical.columns if col != TARGET
        },
    }


def make_report(summary: dict) -> str:
    """Собрать краткий Markdown отчёт без выдуманных интерпретаций."""
    yes = summary["target_counts"].get("Yes", 0)
    no = summary["target_counts"].get("No", 0)
    lines = [
        "# EDA: IBM HR Analytics Employee Attrition & Performance", "",
        "> Это исследование учебного датасета. Метка Attrition историческая; отчёт не подтверждает прогноз будущего увольнения.", "",
        "## Происхождение файла", "",
        f"- Файл: `{summary['source_file']}`",
        f"- SHA-256: `{summary['source_sha256']}`",
        "- Источник по сопроводительной информации: IBM HR Analytics Employee Attrition & Performance (Kaggle). Дата загрузки в проект: 11.11.2026.", "",
        "## Структура и качество", "",
        f"- Размер: {summary['rows']} строк × {summary['columns']} полей.",
        f"- Пустые ячейки: {summary['missing_cells']}.",
        f"- Полные дубликаты строк: {summary['duplicate_rows']}.",
        f"- Постоянные поля: {', '.join(summary['constant_columns']) or 'нет'}.",
        f"- Уникальных EmployeeNumber: {summary['identifier_unique']['EmployeeNumber']} из {summary['rows']}.", "",
        "### Типы и диапазоны столбцов", "",
        "| Поле | Тип при чтении | Уникальных значений / диапазон |", "|---|---|---:|",
    ]
    lines.extend(
        f"| {name} | {dtype} | {summary['numeric_ranges'][name]['unique']} / {summary['numeric_ranges'][name]['min']}–{summary['numeric_ranges'][name]['max']} |"
        if name in summary["numeric_ranges"] else
        f"| {name} | {dtype} | {summary['categorical_cardinality'][name]} |"
        for name, dtype in summary["dtypes"].items()
    )
    lines += ["", "## Целевая метка", "", f"- Attrition = Yes: {yes} ({summary['target_percent'].get('Yes', 0):.2f}%).", f"- Attrition = No: {no} ({summary['target_percent'].get('No', 0):.2f}%).", "- Наблюдается дисбаланс классов; Accuracy не должна быть единственной метрикой.", "", "### Доли Attrition=Yes по категориям (группы от 30 записей)", "", "Значения описательные: категории не сопоставимы без учёта смешивающих факторов и не доказывают причинность.", ""]
    for col, categories in summary["attrition_rate_by_category"].items():
        if categories:
            lines.extend([f"**{col}**", "", "| Значение | Записей | Yes | Доля Yes |", "|---|---:|---:|---:|"])
            lines.extend(f"| {value} | {stats['count']} | {stats['yes']} | {stats['rate_pct']:.2f}% |" for value, stats in categories.items())
            lines.append("")
    lines += ["## Потенциальная утечка и исключаемые поля", "", "- `Attrition` — целевой столбец и не должен входить в X.", "- `EmployeeNumber` — идентификатор: исключить из признаков модели.", "- `EmployeeCount`, `Over18`, `StandardHours` постоянны в этом файле и не несут различающей информации; исключить из модели.", "- Кандидаты на исключение из предикторов из-за чувствительности: `Age`, `Gender`, `MaritalStatus`. Их возможное использование только для отдельного аудита справедливости требует согласования и корректного основания.", "- У дат наблюдений и увольнения нет значений. Поэтому нельзя доказать, что прочие поля были доступны до исхода; случайное разбиение проверяет лишь ретроспективное различение исторической метки.", "", "## Первичные решения по подготовке", "", "- Пропусков в исходном файле нет; будущий Pipeline не должен обучать преобразования на тестовой части.", "- Категориальные признаки кодировать через OneHotEncoder внутри Pipeline; числовые масштабировать для Logistic Regression.", "- Стратифицированный split и candidate X зафиксированы отдельно; KPI-демоданные создаются отдельным генератором и не используются моделью.", ""]
    lines += ["", "## Проверки доменов", "", "Проверялись базовые ограничения шкал, неотрицательность числовых значений и логика стажа относительно стажа в компании.", "", "| Проверка | Нарушений |", "|---|---:|"]
    lines.extend(f"| {name} | {count} |" for name, count in summary["domain_violations"].items())
    lines += ["", "## Кандидатный набор признаков MVP", "", "Список зафиксирован в `src/features/feature_config.py`; target, ID, постоянные и чувствительные кандидаты исключены.", "", ", ".join(f"`{column}`" for column in summary["model_candidate_features"]), "", "## Ограничения", "", "- Набор синтетический и не подтверждает переносимость результата на конкретную компанию.", "- Нет дат наблюдений, точных дат увольнения и достаточной информации о добровольности; временную доступность остальных признаков доказать нельзя.", "- В IBM наборе нет истории KPI; отдельный синтетический ряд используется только для демонстрации UI и не участвует в проверке модели.", ""]
    return "\n".join(lines)


def run_eda() -> dict:
    frame = load_data()
    summary = build_summary(frame)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    # Сохраняем копию после проверки схемы; очистка или преобразования пока не выполняются.
    frame.to_csv(PROCESSED_DIR / "ibm_hr_validated.csv", index=False)
    (REPORT_DIR / "eda_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (REPORT_DIR / "eda_report.md").write_text(make_report(summary), encoding="utf-8")
    return summary


if __name__ == "__main__":
    result = run_eda()
    print(f"EDA завершён: {result['rows']} строк, {result['columns']} полей")
    print(f"Классы Attrition: {result['target_counts']}")
    print(f"Отчёт: {REPORT_DIR / 'eda_report.md'}")
