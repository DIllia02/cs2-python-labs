# ЛР №4: NVD API та тестування (варіант 9)

Правило: `baseScore >= 5.0` і `attackVector == LOCAL` у тій самій вибраній
оцінці CVSS v3.1 -> `review`, інакше `other`.

## Встановлення
    pip install -r requirements.txt

## Запуск
Локально (без мережі):

    python -m labs.lab04.main --cve CVE-2099-10001 --input labs/lab04/data/nvd_sample.json

Один ручний запит до NVD (необов'язково `NVD_API_KEY` у змінній середовища):

    python -m labs.lab04.main --cve CVE-2021-44228

Коди завершення: 0 - звіт сформовано; 1 - помилка отримання/читання/перевірки;
2 - неправильні аргументи або номер варіанта.

## Формат звіту
`cve_id, variant, description, vuln_status, cvss_version, score, score_source,
vector, rule{threshold, field, expected}, observed, decision`
(`not_found | rejected | insufficient_data | review | other`).

## Перевірки
    python -m pytest labs/lab04/tests -q
    ruff check labs/lab04
    ruff format --check labs/lab04
