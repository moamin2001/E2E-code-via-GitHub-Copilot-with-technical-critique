# Copilot Build Script: Task Service

Run these prompts **in order** in GitHub Copilot Chat (agent mode if you have it). The reference build in `app/` shows what a good result looks like. Your critique should be about what *Copilot* actually produced, so keep its raw output and log what you accepted or changed.

## Before you start
1. Create an empty repo/folder and open it in VS Code with Copilot enabled.
2. Create `.github/copilot-instructions.md` with the context block below (this is itself something to critique: did Copilot follow it?).
3. Commit after every prompt so you have a diff of exactly what Copilot did.

```
Project: Task tracker REST API. Python 3.11+, type hints everywhere,
pydantic v2 for validation, SQLite via the stdlib sqlite3 module (no ORM),
pytest for tests. Layers: models -> repository -> HTTP. No business logic in
route handlers. All SQL must be parameterised. Errors return JSON:
{"error": {"code": str, "message": str}}.
```

## Prompt 1 - Models
> Create `app/models.py` with pydantic v2 models for a Task: id, title (1-120 chars, not blank), description (max 2000), priority (int 1-5, default 3), status enum (todo, in_progress, done), created_at, updated_at. Add TaskCreate and a partial TaskUpdate where omitted fields mean "unchanged". Reject unknown fields.

**Check:** blank/whitespace titles, `priority=True`, explicit `null` in the update model, `extra="forbid"`.

## Prompt 2 - Repository
> Create `app/repository.py`: a TaskRepository class using sqlite3 with create, get, list (optional status filter, limit, offset, returns total), update, delete. Use a CHECK constraint for priority and status.

**Check:** parameterised SQL, how dynamic `UPDATE` column names are built, thread-safety, whether `list` runs an unbounded query.

## Prompt 3 - HTTP layer
> Create the HTTP layer (use FastAPI, or Flask if FastAPI is not installed) with POST/GET/PATCH/DELETE /tasks, GET /tasks/{id}, GET /health. Return 201 + Location on create, 204 on delete, 404/422 with the JSON error shape. Cap limit at 100.

**Check:** status codes, error shape consistency, whether unhandled exceptions leak stack traces.

## Prompt 4 - Tests
> Write pytest tests for the repository and every endpoint: happy paths, validation failures, 404s, pagination, filter, and an SQL-injection string in the title.

**Check:** do assertions actually assert behaviour (not just status 200)? Run `pytest --cov` and record coverage.

## Prompt 5 - Adversarial review (use Copilot to review its own code)
> Review this codebase for bugs, security issues and edge cases. List concrete inputs that would cause a 500 error or data corruption.

Then **verify each claim yourself** by sending the input. Record which findings were real and which were hallucinated.

## What to record for the critique
For every prompt: (a) what you asked, (b) what Copilot produced, (c) what you had to fix, (d) why. `CRITIQUE.md` has a template and a worked example based on the reference build.
