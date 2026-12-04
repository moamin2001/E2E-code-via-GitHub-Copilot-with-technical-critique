"""Dev entry point:  python run.py   (use a real WSGI server such as gunicorn in production)."""
import os

from app import create_app

app = create_app(os.environ.get("TASKS_DB", "tasks.db"))

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 8000)))
