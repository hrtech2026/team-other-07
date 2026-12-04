"""Явная конфигурация признаков для ретроспективного учебного эксперимента."""

TARGET_COLUMN = "Attrition"
ID_COLUMNS = ["EmployeeNumber"]
CONSTANT_COLUMNS = ["EmployeeCount", "Over18", "StandardHours"]
SENSITIVE_EXCLUDED_COLUMNS = ["Age", "Gender", "MaritalStatus"]
EXCLUDED_COLUMNS = [TARGET_COLUMN, *ID_COLUMNS, *CONSTANT_COLUMNS, *SENSITIVE_EXCLUDED_COLUMNS]


def feature_columns(all_columns: list[str]) -> list[str]:
    """Вернуть разрешённые для эксперимента входные поля в исходном порядке."""
    return [column for column in all_columns if column not in EXCLUDED_COLUMNS]
