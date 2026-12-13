# ЛР №3 — FastAPI + SQLite (варіант 9)

**Предметна область:** облік часу опрацювання повідомлень про події безпеки.

| Поле | Значення |
|------|----------|
| Категорії | `siem`, `helpdesk`, `monitoring` — джерело повідомлення |
| `value` | тривалість опрацювання, хвилини (`float`, >= 0, без NaN/inf) |
| `status` | `new`, `in_progress`, `done` — стан перевірки вимірювання |
| Поріг | 15.0 хв — вимірювання від цього значення потребують уваги |

## Встановлення

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Створення та заповнення бази

Команди виконуються з кореня репозиторію.

```bash
python -m labs.lab03.database    # створити таблиці
python -m labs.lab03.seed        # 3 категорії та 8 записів
```

Повторний запуск `seed` не змінює непорожню базу. Щоб почати заново, видаліть
`labs/lab03/data/lab3.sqlite3`.

## Запуск API

```bash
uvicorn labs.lab03.main:app --reload --host 127.0.0.1 --port 8000
```

Swagger UI: http://127.0.0.1:8000/docs, OpenAPI: http://127.0.0.1:8000/openapi.json

## Приклади запитів

```bash
curl -i "http://127.0.0.1:8000/ping"
curl -i "http://127.0.0.1:8000/categories"
curl -i "http://127.0.0.1:8000/records?category_id=1&status=new&limit=5&offset=0"
curl -i "http://127.0.0.1:8000/records?min_value=15"

curl -i -X POST "http://127.0.0.1:8000/records" \
  -H "Content-Type: application/json" \
  -d '{"code":"V09-TEST","title":"Тестове вимірювання","category_id":1,"value":20.5,"status":"new"}'

curl -i -X POST "http://127.0.0.1:8000/records/bulk" \
  -H "Content-Type: application/json" \
  -d '[{"code":"V09-ROLLBACK","title":"Перший елемент","category_id":1,"value":4.0,"status":"new"},
       {"code":"V09-01","title":"Дублікат коду","category_id":2,"value":5.0,"status":"new"}]'
```

## Перевірка стилю

```bash
ruff check labs/lab03
ruff format --check labs/lab03
```
