import pytest

from app import create_app


@pytest.fixture()
def client():
    app = create_app(":memory:")
    app.config["TESTING"] = False  # exercise the real error handlers
    return app.test_client()


def make(client, **over):
    payload = {"title": "Write report", "priority": 2, **over}
    return client.post("/tasks", json=payload)


def test_health(client):
    assert client.get("/health").get_json() == {"status": "ok"}


def test_create_returns_201_location_and_defaults(client):
    r = make(client)
    assert r.status_code == 201
    body = r.get_json()
    assert r.headers["Location"] == f"/tasks/{body['id']}"
    assert body["status"] == "todo" and body["description"] == ""


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": ""},
        {"title": "   "},
        {"title": "x" * 121},
        {"title": "ok", "priority": 0},
        {"title": "ok", "priority": 6},
        {"title": "ok", "priority": "high"},
        {"title": "ok", "unknown": 1},
    ],
)
def test_create_rejects_invalid(client, payload):
    r = client.post("/tasks", json=payload)
    assert r.status_code == 422
    assert r.get_json()["error"]["code"] == "validation_error"


def test_create_rejects_non_object_and_bad_json(client):
    assert client.post("/tasks", json=[1, 2]).status_code == 400
    r = client.post("/tasks", data="{not json", content_type="application/json")
    assert r.status_code == 400


def test_get_and_404(client):
    tid = make(client).get_json()["id"]
    assert client.get(f"/tasks/{tid}").status_code == 200
    r = client.get("/tasks/9999")
    assert r.status_code == 404 and r.get_json()["error"]["code"] == "not_found"


def test_partial_update_only_changes_sent_fields(client):
    tid = make(client, description="keep me").get_json()["id"]
    r = client.patch(f"/tasks/{tid}", json={"status": "done"})
    body = r.get_json()
    assert r.status_code == 200
    assert body["status"] == "done" and body["description"] == "keep me" and body["title"] == "Write report"


def test_update_validation_and_missing(client):
    tid = make(client).get_json()["id"]
    assert client.patch(f"/tasks/{tid}", json={"status": "nope"}).status_code == 422
    assert client.patch("/tasks/9999", json={"status": "done"}).status_code == 404


@pytest.mark.parametrize("body", [{"title": None}, {"priority": None}, {"status": None}, {"description": None}])
def test_patch_explicit_null_is_422_not_500(client, body):
    # Regression: this used to hit a NOT NULL constraint and return 500.
    tid = make(client).get_json()["id"]
    assert client.patch(f"/tasks/{tid}", json=body).status_code == 422


@pytest.mark.parametrize("bad", [True, 2.5, "2"])
def test_priority_is_strict_integer(client, bad):
    assert client.post("/tasks", json={"title": "t", "priority": bad}).status_code == 422


def test_empty_patch_is_noop(client):
    tid = make(client).get_json()["id"]
    assert client.patch(f"/tasks/{tid}", json={}).status_code == 200


def test_delete(client):
    tid = make(client).get_json()["id"]
    assert client.delete(f"/tasks/{tid}").status_code == 204
    assert client.delete(f"/tasks/{tid}").status_code == 404


def test_list_filter_sort_and_pagination(client):
    make(client, title="low", priority=5)
    make(client, title="high", priority=1)
    t3 = make(client, title="mid", priority=3).get_json()["id"]
    client.patch(f"/tasks/{t3}", json={"status": "done"})

    body = client.get("/tasks").get_json()
    assert [t["title"] for t in body["items"]] == ["high", "mid", "low"]
    assert body["total"] == 3

    done = client.get("/tasks?status=done").get_json()
    assert done["total"] == 1 and done["items"][0]["title"] == "mid"

    page = client.get("/tasks?limit=1&offset=1").get_json()
    assert len(page["items"]) == 1 and page["items"][0]["title"] == "mid" and page["total"] == 3


@pytest.mark.parametrize("qs", ["status=bogus", "limit=0", "limit=101", "limit=abc", "offset=-1"])
def test_list_rejects_bad_query(client, qs):
    assert client.get(f"/tasks?{qs}").status_code == 422


def test_sql_injection_attempt_is_stored_literally(client):
    evil = "x'); DROP TABLE tasks;--"
    assert make(client, title=evil).status_code == 201
    assert client.get("/tasks").get_json()["items"][0]["title"] == evil


def test_oversized_body_rejected(client):
    r = client.post("/tasks", data="a" * (70 * 1024), content_type="application/json")
    assert r.status_code == 413


def test_unknown_route_and_method(client):
    assert client.get("/nope").status_code == 404
    assert client.put("/tasks").status_code == 405
