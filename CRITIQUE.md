# Technical Critique: Task Service Module

> **Provenance note (read first).** The code in `app/` and `tests/` is a *reference build* written by Claude, **not** GitHub Copilot output. Claude cannot run Copilot. Part A critiques that reference build with evidence. Part B is the template you fill in from your own Copilot session. If your assignment requires Copilot-authored code, submit Part B based on your real Copilot output and do not present the reference build as Copilot's work.

## Part A - Critique of the reference build

### 1. Scope and verification
A layered REST API (models -> SQLite repository -> HTTP) with 6 endpoints, 37 pytest tests, all passing. Built on **Flask** rather than FastAPI because FastAPI/httpx were not installed in the build environment and installs were blocked; the layering means only `api.py` would change.

### 2. Strengths
- **Separation of concerns.** Handlers only parse, delegate, and serialise; validation lives in pydantic models, SQL in one class.
- **Defence in depth.** Pydantic validates input *and* SQLite `CHECK` constraints enforce invariants, so a bypassed validator cannot corrupt data (tested directly in `test_repository.py`).
- **Injection safety.** All values are bound parameters. The only dynamic SQL is column names, taken from a hard-coded whitelist (`_UPDATABLE`), never from input. A test stores `'); DROP TABLE tasks;--` literally.
- **Consistent error contract.** Every failure (validation, 404, 405, 413, unhandled 500) returns `{"error": {"code", "message"}}`; 500s are logged server-side and never leak tracebacks.
- **Bounded resources.** `limit` capped at 100, request bodies capped at 64 KB, pagination returns `total`.
- **PATCH semantics are explicit**: omitted = unchanged, via `model_dump(exclude_unset=True)`.

### 3. Defects found by probing (and fixed)
| # | Input | Before | After |
|---|-------|--------|-------|
| D1 | `PATCH {"title": null}` (also priority, status) | **500** - `NOT NULL constraint failed` | 422 validation error |
| D2 | `POST {"priority": true}` / `2.5` / `"2"` | Accepted (pydantic lax coercion: `true` became 1) | 422 (`strict=True`) |

**Root cause of D1:** `Optional[X] = None` conflates "field omitted" with "field explicitly null". The unit tests I wrote first never sent a null, so 30/30 green hid a real 500. Lesson: **a passing suite only proves the cases its author imagined.** Regression tests now cover both.

### 4. Remaining weaknesses (not fixed - disclose them)
1. **Concurrency.** One shared `sqlite3` connection with `check_same_thread=False` and no lock. Interleaved `with conn:` blocks from multiple threads can commit or roll back each other's work. Fix: connection per request, or a `threading.Lock`, or move to Postgres. *No concurrent test exists, so this is untested, not proven safe.*
2. **No authentication/authorisation, rate limiting, or CORS policy.** Fine for a coursework module; unacceptable if exposed.
3. **No migrations.** Schema is `CREATE TABLE IF NOT EXISTS`; any column change needs Alembic or similar.
4. **Timestamps stored as ISO text** at second resolution; `updated_at >= created_at` is the strongest assertion possible and it is weak. Prefer integer epoch or timezone-aware `TIMESTAMP` with finer resolution.
5. **Offset pagination** degrades on large tables and is unstable under concurrent inserts; keyset pagination would be better at scale.
6. **No optimistic concurrency** (ETag / version column): two clients PATCHing the same task get last-write-wins silently.
7. **Test gaps:** no coverage measurement (the `coverage` package was not run), no load or concurrency tests, `Location` header tested for format only, test DB is `:memory:` so file-path/persistence behaviour is unverified.
8. **Flask vs FastAPI:** loses auto-generated OpenAPI docs and native async; request parsing is hand-rolled, which is exactly where D1-style bugs hide.
9. **Dev server only.** `run.py` uses Flask's built-in server; production needs gunicorn/uwsgi behind a proxy.

### 5. Verdict
Solid, readable, safe-by-construction against injection, and correct on the tested surface. Not production-ready: the shared-connection concurrency issue is the most important open risk, followed by missing auth. Estimated effort to harden: about 1-2 days.

---

## Part B - Template: critique of *your* Copilot session

Fill one row per prompt in `COPILOT_PROMPTS.md`.

| Prompt | What Copilot produced | Accepted as-is? | What I fixed and why | Evidence (test, diff, command) |
|---|---|---|---|---|
| 1 Models | | | | |
| 2 Repository | | | | |
| 3 HTTP layer | | | | |
| 4 Tests | | | | |
| 5 Self-review | | | Findings real: _/_ ; hallucinated: _ | |

### Questions to answer in prose (about 1 page)
1. **Correctness:** which Copilot outputs were wrong, and how did you detect it? (Try the probes from Part A: `null` in PATCH, `priority: true`, concurrent writes, `limit=-1`.)
2. **Security:** did it parameterise all SQL? Did it build any query by string formatting of input?
3. **Test quality:** did its tests assert behaviour or just status codes? What was line/branch coverage? Which important case did it never test?
4. **Instruction following:** did it respect `.github/copilot-instructions.md` (layering, error shape)?
5. **Self-review reliability:** how many of Prompt 5's claimed bugs reproduced?
6. **Productivity trade-off:** time saved versus time spent reviewing. Would you ship it unreviewed? Why not?
7. **Conclusion:** one paragraph on where Copilot helped and where human judgement was indispensable.

### Strong critique checklist
- [ ] Every claim backed by a reproducible input or a diff
- [ ] Distinguishes "Copilot's bug" from "my prompt was vague"
- [ ] Reports what Copilot got *right*, not only failures
- [ ] Lists limitations you did **not** fix
