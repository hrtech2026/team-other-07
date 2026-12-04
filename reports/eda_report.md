# EDA: IBM HR Analytics Employee Attrition & Performance

> Это исследование учебного датасета. Метка Attrition историческая; отчёт не подтверждает прогноз будущего увольнения.

## Происхождение файла

- Файл: `WA_Fn-UseC_-HR-Employee-Attrition.csv`
- SHA-256: `a5c31e38bd7fafc9bc333884eb181b06b41b8e5e488e8f7ccb27199fb3be7659`
- Источник по сопроводительной информации: IBM HR Analytics Employee Attrition & Performance (Kaggle). Дата загрузки в проект: 11.11.2026.

## Структура и качество

- Размер: 1470 строк × 35 полей.
- Пустые ячейки: 0.
- Полные дубликаты строк: 0.
- Постоянные поля: EmployeeCount, Over18, StandardHours.
- Уникальных EmployeeNumber: 1470 из 1470.

### Типы и диапазоны столбцов

| Поле | Тип при чтении | Уникальных значений / диапазон |
|---|---|---:|
| Age | int64 | 43 / 18–60 |
| Attrition | object | 2 |
| BusinessTravel | object | 3 |
| DailyRate | int64 | 886 / 102–1499 |
| Department | object | 3 |
| DistanceFromHome | int64 | 29 / 1–29 |
| Education | int64 | 5 / 1–5 |
| EducationField | object | 6 |
| EmployeeCount | int64 | 1 / 1–1 |
| EmployeeNumber | int64 | 1470 / 1–2068 |
| EnvironmentSatisfaction | int64 | 4 / 1–4 |
| Gender | object | 2 |
| HourlyRate | int64 | 71 / 30–100 |
| JobInvolvement | int64 | 4 / 1–4 |
| JobLevel | int64 | 5 / 1–5 |
| JobRole | object | 9 |
| JobSatisfaction | int64 | 4 / 1–4 |
| MaritalStatus | object | 3 |
| MonthlyIncome | int64 | 1349 / 1009–19999 |
| MonthlyRate | int64 | 1427 / 2094–26999 |
| NumCompaniesWorked | int64 | 10 / 0–9 |
| Over18 | object | 1 |
| OverTime | object | 2 |
| PercentSalaryHike | int64 | 15 / 11–25 |
| PerformanceRating | int64 | 2 / 3–4 |
| RelationshipSatisfaction | int64 | 4 / 1–4 |
| StandardHours | int64 | 1 / 80–80 |
| StockOptionLevel | int64 | 4 / 0–3 |
| TotalWorkingYears | int64 | 40 / 0–40 |
| TrainingTimesLastYear | int64 | 7 / 0–6 |
| WorkLifeBalance | int64 | 4 / 1–4 |
| YearsAtCompany | int64 | 37 / 0–40 |
| YearsInCurrentRole | int64 | 19 / 0–18 |
| YearsSinceLastPromotion | int64 | 16 / 0–15 |
| YearsWithCurrManager | int64 | 18 / 0–17 |

## Целевая метка

- Attrition = Yes: 237 (16.12%).
- Attrition = No: 1233 (83.88%).
- Наблюдается дисбаланс классов; Accuracy не должна быть единственной метрикой.

### Доли Attrition=Yes по категориям (группы от 30 записей)

Значения описательные: категории не сопоставимы без учёта смешивающих факторов и не доказывают причинность.

**BusinessTravel**

| Значение | Записей | Yes | Доля Yes |
|---|---:|---:|---:|
| Non-Travel | 150 | 12 | 8.00% |
| Travel_Frequently | 277 | 69 | 24.91% |
| Travel_Rarely | 1043 | 156 | 14.96% |

**Department**

| Значение | Записей | Yes | Доля Yes |
|---|---:|---:|---:|
| Human Resources | 63 | 12 | 19.05% |
| Research & Development | 961 | 133 | 13.84% |
| Sales | 446 | 92 | 20.63% |

**EducationField**

| Значение | Записей | Yes | Доля Yes |
|---|---:|---:|---:|
| Life Sciences | 606 | 89 | 14.69% |
| Marketing | 159 | 35 | 22.01% |
| Medical | 464 | 63 | 13.58% |
| Other | 82 | 11 | 13.41% |
| Technical Degree | 132 | 32 | 24.24% |

**Gender**

| Значение | Записей | Yes | Доля Yes |
|---|---:|---:|---:|
| Female | 588 | 87 | 14.80% |
| Male | 882 | 150 | 17.01% |

**JobRole**

| Значение | Записей | Yes | Доля Yes |
|---|---:|---:|---:|
| Healthcare Representative | 131 | 9 | 6.87% |
| Human Resources | 52 | 12 | 23.08% |
| Laboratory Technician | 259 | 62 | 23.94% |
| Manager | 102 | 5 | 4.90% |
| Manufacturing Director | 145 | 10 | 6.90% |
| Research Director | 80 | 2 | 2.50% |
| Research Scientist | 292 | 47 | 16.10% |
| Sales Executive | 326 | 57 | 17.48% |
| Sales Representative | 83 | 33 | 39.76% |

**MaritalStatus**

| Значение | Записей | Yes | Доля Yes |
|---|---:|---:|---:|
| Divorced | 327 | 33 | 10.09% |
| Married | 673 | 84 | 12.48% |
| Single | 470 | 120 | 25.53% |

**Over18**

| Значение | Записей | Yes | Доля Yes |
|---|---:|---:|---:|
| Y | 1470 | 237 | 16.12% |

**OverTime**

| Значение | Записей | Yes | Доля Yes |
|---|---:|---:|---:|
| No | 1054 | 110 | 10.44% |
| Yes | 416 | 127 | 30.53% |

## Потенциальная утечка и исключаемые поля

- `Attrition` — целевой столбец и не должен входить в X.
- `EmployeeNumber` — идентификатор: исключить из признаков модели.
- `EmployeeCount`, `Over18`, `StandardHours` постоянны в этом файле и не несут различающей информации; исключить из модели.
- Кандидаты на исключение из предикторов из-за чувствительности: `Age`, `Gender`, `MaritalStatus`. Их возможное использование только для отдельного аудита справедливости требует согласования и корректного основания.
- У дат наблюдений и увольнения нет значений. Поэтому нельзя доказать, что прочие поля были доступны до исхода; случайное разбиение проверяет лишь ретроспективное различение исторической метки.

## Первичные решения по подготовке

- Пропусков в исходном файле нет; будущий Pipeline не должен обучать преобразования на тестовой части.
- Категориальные признаки кодировать через OneHotEncoder внутри Pipeline; числовые масштабировать для Logistic Regression.
- Стратифицированный split и candidate X зафиксированы отдельно; KPI-демоданные создаются отдельным генератором и не используются моделью.


## Проверки доменов

Проверялись базовые ограничения шкал, неотрицательность числовых значений и логика стажа относительно стажа в компании.

| Проверка | Нарушений |
|---|---:|
| age_below_18 | 0 |
| education_outside_1_5 | 0 |
| ordinal_scale_outside_1_4 | 0 |
| job_level_outside_1_5 | 0 |
| performance_rating_outside_3_4 | 0 |
| negative_values | 0 |
| role_tenure_exceeds_company | 0 |
| manager_tenure_exceeds_company | 0 |
| promotion_tenure_exceeds_company | 0 |

## Кандидатный набор признаков MVP

Список зафиксирован в `src/features/feature_config.py`; target, ID, постоянные и чувствительные кандидаты исключены.

`BusinessTravel`, `DailyRate`, `Department`, `DistanceFromHome`, `Education`, `EducationField`, `EnvironmentSatisfaction`, `HourlyRate`, `JobInvolvement`, `JobLevel`, `JobRole`, `JobSatisfaction`, `MonthlyIncome`, `MonthlyRate`, `NumCompaniesWorked`, `OverTime`, `PercentSalaryHike`, `PerformanceRating`, `RelationshipSatisfaction`, `StockOptionLevel`, `TotalWorkingYears`, `TrainingTimesLastYear`, `WorkLifeBalance`, `YearsAtCompany`, `YearsInCurrentRole`, `YearsSinceLastPromotion`, `YearsWithCurrManager`

## Ограничения

- Набор синтетический и не подтверждает переносимость результата на конкретную компанию.
- Нет дат наблюдений, точных дат увольнения и достаточной информации о добровольности; временную доступность остальных признаков доказать нельзя.
- В IBM наборе нет истории KPI; отдельный синтетический ряд используется только для демонстрации UI и не участвует в проверке модели.
