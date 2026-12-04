"""HTTP layer (Flask app factory). Thin: parse -> call repository -> serialise."""
from __future__ import annotations

from typing import Optional

from flask import Flask, jsonify, request
from pydantic import ValidationError

from .models import Status, TaskCreate, TaskUpdate
from .repository import TaskRepository

MAX_LIMIT = 100


def create_app(db_path: str = ":memory:") -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024  # reject oversized bodies
    repo = TaskRepository(db_path)

    def error(status: int, code: str, message: str, details=None):
        body = {"error": {"code": code, "message": message}}
        if details is not None:
            body["error"]["details"] = details
        return jsonify(body), status

    def json_body():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return None
        return data

    def validation_error(exc: ValidationError):
        details = [
            {"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]}
            for e in exc.errors(include_url=False, include_context=False, include_input=False)
        ]
        return error(422, "validation_error", "Request body failed validation", details)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"})

    @app.post("/tasks")
    def create_task():
        body = json_body()
        if body is None:
            return error(400, "invalid_json", "Body must be a JSON object")
        try:
            data = TaskCreate.model_validate(body)
        except ValidationError as exc:
            return validation_error(exc)
        task = repo.create(data)
        resp = jsonify(task.model_dump(mode="json"))
        resp.status_code = 201
        resp.headers["Location"] = f"/tasks/{task.id}"
        return resp

    @app.get("/tasks")
    def list_tasks():
        status: Optional[Status] = None
        raw_status = request.args.get("status")
        if raw_status is not None:
            try:
                status = Status(raw_status)
            except ValueError:
                return error(422, "validation_error", f"status must be one of {[s.value for s in Status]}")
        try:
            limit = int(request.args.get("limit", 20))
            offset = int(request.args.get("offset", 0))
        except ValueError:
            return error(422, "validation_error", "limit and offset must be integers")
        if not (1 <= limit <= MAX_LIMIT) or offset < 0:
            return error(422, "validation_error", f"limit must be 1..{MAX_LIMIT} and offset >= 0")
        tasks, total = repo.list(status, limit, offset)
        return jsonify(
            {"items": [t.model_dump(mode="json") for t in tasks], "total": total, "limit": limit, "offset": offset}
        )

    @app.get("/tasks/<int:task_id>")
    def get_task(task_id: int):
        task = repo.get(task_id)
        if task is None:
            return error(404, "not_found", f"Task {task_id} not found")
        return jsonify(task.model_dump(mode="json"))

    @app.patch("/tasks/<int:task_id>")
    def update_task(task_id: int):
        body = json_body()
        if body is None:
            return error(400, "invalid_json", "Body must be a JSON object")
        try:
            data = TaskUpdate.model_validate(body)
        except ValidationError as exc:
            return validation_error(exc)
        task = repo.update(task_id, data)
        if task is None:
            return error(404, "not_found", f"Task {task_id} not found")
        return jsonify(task.model_dump(mode="json"))

    @app.delete("/tasks/<int:task_id>")
    def delete_task(task_id: int):
        if not repo.delete(task_id):
            return error(404, "not_found", f"Task {task_id} not found")
        return "", 204

    @app.errorhandler(404)
    def _404(_):
        return error(404, "not_found", "Route not found")

    @app.errorhandler(405)
    def _405(_):
        return error(405, "method_not_allowed", "Method not allowed")

    @app.errorhandler(413)
    def _413(_):
        return error(413, "payload_too_large", "Request body too large")

    @app.errorhandler(Exception)
    def _500(exc):
        app.logger.exception("Unhandled error: %s", exc)
        return error(500, "internal_error", "Internal server error")

    return app
