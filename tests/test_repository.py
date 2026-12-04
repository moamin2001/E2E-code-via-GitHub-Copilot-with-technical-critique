import pytest

from app.models import Status, TaskCreate, TaskUpdate
from app.repository import TaskRepository


@pytest.fixture()
def repo():
    return TaskRepository(":memory:")


def test_create_and_get_roundtrip(repo):
    t = repo.create(TaskCreate(title="  padded  ", priority=4))
    assert t.title == "padded"  # whitespace stripped by the model
    assert repo.get(t.id) == t


def test_update_bumps_updated_at_and_keeps_created_at(repo):
    t = repo.create(TaskCreate(title="a"))
    u = repo.update(t.id, TaskUpdate(status=Status.IN_PROGRESS))
    assert u.status is Status.IN_PROGRESS
    assert u.created_at == t.created_at and u.updated_at >= t.updated_at


def test_update_missing_returns_none(repo):
    assert repo.update(42, TaskUpdate(title="x")) is None


def test_delete_missing_returns_false(repo):
    assert repo.delete(42) is False


def test_db_level_check_constraint_backs_up_validation(repo):
    import sqlite3

    with pytest.raises(sqlite3.IntegrityError):
        repo._conn.execute(
            "INSERT INTO tasks (title, priority, status, created_at, updated_at)"
            " VALUES ('x', 9, 'todo', 'n', 'n')"
        )
