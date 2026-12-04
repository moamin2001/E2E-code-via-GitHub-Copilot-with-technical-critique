# Task Service

A small REST API for tracking tasks. Python, Flask, pydantic v2 and SQLite, organised in three layers: models, repository and HTTP.

> **Note on authorship:** this is a reference build written by Claude, not GitHub Copilot output. See `COPILOT_PROMPTS.md` to build it with Copilot and `CRITIQUE.md` for the technical critique.

## Features

- Create, read, update (partial), delete and list tasks
- Filter by status, sort by priority, paginate with `limit` and `offset`
- Input validation with consistent JSON errors
- Parameterised SQL and database `CHECK` constraints
- 37 pytest tests

## Project structure

```
task_service/
├── app/
│   ├── __init__.py       # exports create_app
│   ├── models.py         # pydantic schemas (Task, TaskCreate, TaskUpdate)
│   ├── repository.py     # SQLite persistence
│   └── api.py            # Flask app factory and routes
├── tests/
│   ├── test_api.py
│   └── test_repository.py
├── run.py                # dev entry point
├── requirements.txt
├── COPILOT_PROMPTS.md    # prompts to run in GitHub Copilot
└── CRITIQUE.md           # technical critique and template
```

## Requirements

- Python 3.11+
- Packages in `requirements.txt` (flask, pydantic, pytest)

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
python run.py
```

The server listens on `http://127.0.0.1:8000`. Settings are read from environment variables:

| Variable   | Default    | Meaning              |
|------------|------------|----------------------|
| `TASKS_DB` | `tasks.db` | SQLite file path     |
| `PORT`     | `8000`     | Port to listen on    |

`run.py` uses Flask's development server. For production, use a WSGI server such as gunicorn behind a reverse proxy.

## Test

```bash
python -m pytest -q
```

## API

| Method | Path          | Description                          | Success |
|--------|---------------|--------------------------------------|---------|
| GET    | `/health`     | Liveness check                       | 200     |
| POST   | `/tasks`      | Create a task                        | 201 + `Location` header |
| GET    | `/tasks`      | List tasks                           | 200     |
| GET    | `/tasks/{id}` | Get one task                         | 200     |
| PATCH  | `/tasks/{id}` | Update only the fields you send      | 200     |
| DELETE | `/tasks/{id}` | Delete a task                        | 204     |

### Task fields

| Field         | Type    | Rules                                    |
|---------------|---------|------------------------------------------|
| `title`       | string  | Required on create, 1-120 chars, not blank |
| `description` | string  | Optional, max 2000 chars, default `""`   |
| `priority`    | integer | 1 (highest) to 5, default 3, strict integer |
| `status`      | enum    | `todo` (default), `in_progress`, `done`  |

Unknown fields are rejected. In a PATCH, omitted fields are left unchanged and an explicit `null` is rejected.

### List query parameters

| Parameter | Default | Rules                          |
|-----------|---------|--------------------------------|
| `status`  | none    | `todo`, `in_progress` or `done` |
| `limit`   | 20      | 1 to 100                       |
| `offset`  | 0       | 0 or more                      |

Results are ordered by priority, then id. The response includes `items`, `total`, `limit` and `offset`.

### Examples

```bash
# Create
curl -i -X POST http://127.0.0.1:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{"title": "Write report", "priority": 2}'

# List tasks that are done, first page of 10
curl "http://127.0.0.1:8000/tasks?status=done&limit=10"

# Mark a task as done
curl -X PATCH http://127.0.0.1:8000/tasks/1 \
  -H "Content-Type: application/json" \
  -d '{"status": "done"}'

# Delete
curl -X DELETE http://127.0.0.1:8000/tasks/1
```

### Error format

Every error returns JSON in the same shape:

```json
{"error": {"code": "validation_error", "message": "Request body failed validation",
           "details": [{"field": "title", "message": "String should have at least 1 character"}]}}
```

| Status | Code                 | When                                  |
|--------|----------------------|---------------------------------------|
| 400    | `invalid_json`       | Body is missing, malformed or not an object |
| 404    | `not_found`          | Task or route does not exist          |
| 405    | `method_not_allowed` | Wrong HTTP method for the route       |
| 413    | `payload_too_large`  | Body larger than 64 KB                |
| 422    | `validation_error`   | Field or query parameter is invalid   |
| 500    | `internal_error`     | Unexpected error (details only in server logs) |

## Known limitations

- One shared SQLite connection across threads, with no locking and no concurrency tests
- No authentication, rate limiting or CORS configuration
- No database migrations
- Last write wins when two clients update the same task

The full list is in `CRITIQUE.md`.
