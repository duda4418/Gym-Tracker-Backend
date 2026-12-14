"""End-to-end tests against a real, migrated PostgreSQL database.

They run only when TEST_DATABASE_URL is set, because they need Postgres-specific
behaviour (ordering, unique constraints, ON CONFLICT). Point it at a throwaway
database that `alembic upgrade head` has already been run against, and start
pytest with DATABASE_URL set to the same value, for example:

    docker run --rm -d --name gym-tracker-test-db -p 55432:5432 \\
      -e POSTGRES_USER=test -e POSTGRES_PASSWORD=test -e POSTGRES_DB=test postgres:16
    export TEST_DATABASE_URL=postgresql://test:test@localhost:55432/test
    DATABASE_URL=$TEST_DATABASE_URL alembic upgrade head
    DATABASE_URL=$TEST_DATABASE_URL pytest app/tests/test_postgres_integration.py
"""

import os
from types import SimpleNamespace
from uuid import uuid4

import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"),
    reason="TEST_DATABASE_URL is not set",
)

import app.api.dependencies as deps  # noqa: E402
from app.db.database import SessionLocal  # noqa: E402
from app.db.models import Exercise, Muscle, User  # noqa: E402


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def make_user(db):
    def _make_user():
        user_id = uuid4()
        user = User(
            id=user_id,
            auth_id=str(uuid4()),
            email=f"{uuid4()}@example.com",
            password_hash="not-a-real-hash",
        )
        db.add(user)
        db.commit()  # returns the connection: the app's pool may hold only one
        return user_id

    return _make_user


@pytest.fixture
def muscle_with_exercises(db):
    muscle_id = uuid4()
    exercise_ids = [uuid4() for _ in range(4)]
    db.add(Muscle(id=muscle_id, name=f"muscle-{uuid4()}"))
    db.flush()
    db.add_all(
        Exercise(id=exercise_id, name=f"exercise-{uuid4()}", muscle_id=muscle_id, rest_time=90)
        for exercise_id in exercise_ids
    )
    db.commit()
    return muscle_id, exercise_ids


def act_as(client, user_id):
    client.app.dependency_overrides[deps.get_current_user] = lambda: SimpleNamespace(id=user_id)


# ---------- rest days ----------


def test_rest_days_round_trip(client, make_user):
    act_as(client, make_user())

    assert client.get("/users/rest-days").json() == {"dates": [], "weekdays": []}

    assert client.put("/users/rest-days/2026-11-05").status_code == 204
    assert client.put("/users/rest-days/2026-11-05").status_code == 204  # idempotent
    assert client.put("/users/rest-days/2026-11-01").status_code == 204
    assert client.get("/users/rest-days").json()["dates"] == ["2026-11-01", "2026-11-05"]

    assert client.delete("/users/rest-days/2026-11-05").status_code == 204
    assert client.delete("/users/rest-days/2026-11-05").status_code == 204  # not set: still 204
    assert client.get("/users/rest-days").json()["dates"] == ["2026-11-01"]

    response = client.put("/users/rest-weekdays", json={"weekdays": [3, 0, 3]})
    assert response.status_code == 200
    assert response.json() == {"dates": ["2026-11-01"], "weekdays": [0, 3]}


@pytest.mark.parametrize("bad_date", ["2026-13-01", "2026-02-30", "26-11-05", "2026-1-5", "today"])
def test_rest_day_rejects_invalid_dates(client, make_user, bad_date):
    act_as(client, make_user())
    response = client.put(f"/users/rest-days/{bad_date}")
    assert response.status_code == 400
    assert set(response.json()["error"]) == {"code", "message"}


@pytest.mark.parametrize("weekdays", [[7], [-1], [1.5], ["1"], [True], "0,3", None])
def test_rest_weekdays_rejects_non_weekday_items(client, make_user, weekdays):
    act_as(client, make_user())
    response = client.put("/users/rest-weekdays", json={"weekdays": weekdays})
    assert response.status_code == 400
    assert "error" in response.json()


def test_rest_days_are_scoped_to_the_caller(client, make_user):
    user_a, user_b = make_user(), make_user()
    act_as(client, user_a)
    client.put("/users/rest-days/2026-11-05")
    client.put("/users/rest-weekdays", json={"weekdays": [1]})

    act_as(client, user_b)
    assert client.get("/users/rest-days").json() == {"dates": [], "weekdays": []}


# ---------- favourites ----------


def test_favourites_are_per_user_and_idempotent(client, make_user, muscle_with_exercises):
    muscle_id, exercise_ids = muscle_with_exercises
    liked = exercise_ids[2]
    user_a, user_b = make_user(), make_user()

    act_as(client, user_a)
    assert client.post("/favorites", json={"exercise_id": str(liked)}).status_code == 204
    assert client.post("/favorites", json={"exercise_id": str(liked)}).status_code == 204
    assert client.get("/favorites").json() == [str(liked)]

    def favourites(path):
        return {item["id"]: item["favourite"] for item in client.get(path).json()}

    for path in ("/exercises", f"/exercises?muscle_id={muscle_id}"):
        act_as(client, user_a)
        assert favourites(path)[str(liked)] is True
        act_as(client, user_b)
        assert favourites(path)[str(liked)] is False

    act_as(client, user_a)
    assert client.get(f"/exercises?muscle_id={muscle_id}").json()[0]["id"] == str(liked)  # liked first

    assert client.delete(f"/favorites/{liked}").status_code == 204
    assert client.delete(f"/favorites/{liked}").status_code == 204
    assert client.get("/favorites").json() == []


def test_patch_exercise_favorite_toggles_only_the_callers_like(client, make_user, muscle_with_exercises):
    _, exercise_ids = muscle_with_exercises
    exercise_id = exercise_ids[0]
    user_a, user_b = make_user(), make_user()

    act_as(client, user_a)
    response = client.patch(f"/exercises/{exercise_id}", json={"favorite": True})
    assert response.status_code == 200
    assert response.json()["favourite"] is True
    assert client.get("/favorites").json() == [str(exercise_id)]

    act_as(client, user_b)
    detail = {item["id"]: item for item in client.get("/exercises").json()}
    assert detail[str(exercise_id)]["favourite"] is False

    act_as(client, user_a)
    response = client.patch(f"/exercises/{exercise_id}", json={"favorite": False})
    assert response.json()["favourite"] is False
    assert client.get("/favorites").json() == []


# ---------- split default exercises ----------


def _split_body(muscle_id, **extra):
    return {"name": "Push", "pic": None, "muscles": [{"muscle_id": str(muscle_id), "nr_of_exercises": 2}], **extra}


def test_split_defaults_keep_order_and_drop_duplicates(client, make_user, muscle_with_exercises):
    muscle_id, ids = muscle_with_exercises
    act_as(client, make_user())
    ordered = [ids[3], ids[0], ids[3], ids[2]]

    created = client.post("/splits", json=_split_body(muscle_id, default_exercise_ids=[str(i) for i in ordered]))
    assert created.status_code == 201
    expected = [str(ids[3]), str(ids[0]), str(ids[2])]
    assert created.json()["default_exercise_ids"] == expected

    split_id = created.json()["id"]
    assert client.get(f"/splits/{split_id}").json()["default_exercise_ids"] == expected
    listed = {split["id"]: split for split in client.get("/splits").json()}
    assert listed[split_id]["default_exercise_ids"] == expected

    reordered = [str(ids[2]), str(ids[3])]
    updated = client.put(f"/splits/{split_id}", json=_split_body(muscle_id, default_exercise_ids=reordered))
    assert updated.status_code == 200
    assert updated.json()["default_exercise_ids"] == reordered


def test_split_without_defaults_returns_empty_list(client, make_user, muscle_with_exercises):
    muscle_id, _ = muscle_with_exercises
    act_as(client, make_user())
    created = client.post("/splits", json=_split_body(muscle_id))
    assert created.json()["default_exercise_ids"] == []


def test_split_unknown_default_exercise_is_422(client, make_user, muscle_with_exercises):
    muscle_id, ids = muscle_with_exercises
    act_as(client, make_user())
    response = client.post(
        "/splits", json=_split_body(muscle_id, default_exercise_ids=[str(ids[0]), str(uuid4())])
    )
    assert response.status_code == 422
    assert set(response.json()["error"]) == {"code", "message"}


def test_split_put_without_field_keeps_defaults(client, make_user, muscle_with_exercises):
    muscle_id, ids = muscle_with_exercises
    act_as(client, make_user())
    defaults = [str(ids[1]), str(ids[0])]
    split_id = client.post("/splits", json=_split_body(muscle_id, default_exercise_ids=defaults)).json()["id"]

    updated = client.put(f"/splits/{split_id}", json={**_split_body(muscle_id), "name": "Renamed"})
    assert updated.status_code == 200
    assert updated.json()["name"] == "Renamed"
    assert updated.json()["default_exercise_ids"] == defaults


def test_start_workout_from_split_with_defaults(client, make_user, muscle_with_exercises):
    muscle_id, ids = muscle_with_exercises
    act_as(client, make_user())
    defaults = [str(ids[2]), str(ids[0]), str(ids[1])]
    split_id = client.post("/splits", json=_split_body(muscle_id, default_exercise_ids=defaults)).json()["id"]

    response = client.post("/workouts", json={"split_id": split_id})
    assert response.status_code == 201
    exercises = response.json()["exercises"]
    assert [item["exercise_id"] for item in exercises] == defaults
    assert [item["order_index"] for item in exercises] == [0, 1, 2]
    assert all(item["superset_group_id"] is None and item["sets"] == [] for item in exercises)

    session_id = response.json()["id"]
    assert [item["exercise_id"] for item in client.get(f"/workouts/{session_id}").json()["exercises"]] == defaults


def test_start_workout_skips_deleted_default_exercise(client, db, make_user, muscle_with_exercises):
    muscle_id, ids = muscle_with_exercises
    act_as(client, make_user())
    defaults = [str(ids[0]), str(ids[1]), str(ids[2])]
    split_id = client.post("/splits", json=_split_body(muscle_id, default_exercise_ids=defaults)).json()["id"]

    db.query(Exercise).filter(Exercise.id == ids[1]).delete()
    db.commit()

    response = client.post("/workouts", json={"split_id": split_id})
    exercises = response.json()["exercises"]
    assert [item["exercise_id"] for item in exercises] == [str(ids[0]), str(ids[2])]
    assert [item["order_index"] for item in exercises] == [0, 1]
    assert client.get(f"/splits/{split_id}").json()["default_exercise_ids"] == [str(ids[0]), str(ids[2])]


def test_start_workout_without_defaults_is_unchanged(client, make_user, muscle_with_exercises):
    muscle_id, _ = muscle_with_exercises
    act_as(client, make_user())
    split_id = client.post("/splits", json=_split_body(muscle_id)).json()["id"]

    response = client.post("/workouts", json={"split_id": split_id})
    assert response.status_code == 201
    assert response.json()["split_id"] == split_id
    assert response.json()["exercises"] == []


def test_workout_history_paging_accepts_limit_100(client, make_user):
    act_as(client, make_user())
    assert client.get("/workouts?limit=100").status_code == 200
    assert client.get("/workouts?limit=100&before=2026-01-01T00:00:00Z").json() == []


# ---------- membership ----------


def test_membership_payments_keep_history(client, make_user):
    user_a, user_b = make_user(), make_user()
    act_as(client, user_a)

    assert client.get("/users/membership").json() is None
    assert client.delete("/users/membership").status_code == 204  # nothing logged yet

    first = client.post("/users/membership", json={"paid_at": "2026-06-08"})
    assert first.status_code == 201
    assert first.json()["paid_at"] == "2026-06-08"
    assert first.json()["expires_at"] == "2026-07-07"  # 30 days counted inclusively
    assert set(first.json()) == {"id", "user_id", "paid_at", "expires_at", "created_at"}

    client.post("/users/membership", json={"paid_at": "2026-08-04"})
    assert client.get("/users/membership").json()["expires_at"] == "2026-09-02"

    act_as(client, user_b)
    assert client.get("/users/membership").json() is None

    act_as(client, user_a)
    assert client.delete("/users/membership").status_code == 204
    assert client.get("/users/membership").json()["paid_at"] == "2026-06-08"  # earlier payment kept

    assert client.post("/users/membership", json={"paid_at": "not-a-date"}).status_code == 400
