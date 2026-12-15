# ЛР №5: парсинг і аналіз даних (варіант 9)

Сфера: погода, добове спостереження станції. x - кількість опадів (мм),
y - швидкість вітру (м/с). Відбір: `y >= 15`.

## Встановлення
    pip install -r requirements.txt

## Запуск
    python -m labs.lab05.main --input-dir labs/lab05/data/variant_09 --output-dir labs/lab05/results/run_01

Каталог результатів має бути новим або порожнім. Створюються:
`clean.csv`, `rejected.csv`, `group_summary.csv`, `summary.json`.

## Перевірки
    python -m pytest labs/lab05/tests -q
    ruff check labs/lab05
    ruff format --check labs/lab05
