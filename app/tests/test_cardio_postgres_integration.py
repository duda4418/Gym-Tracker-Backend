"""Cardio sets end to end against a real, migrated PostgreSQL database.

Runs only when TEST_DATABASE_URL is set; see test_postgres_integration.py for the setup.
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
from app.db.models import Exercise, Muscle, User, WorkoutSet  # noqa: E402

CARDIO_KEYS = (
    "duration_seconds",
    "incline_value",
    "incline_unit",
    "speed_kmh",
    "distance_m",
    "elevation_gain_m",
    "resistance",
    "level",
    "cadence_rpm",
    "floors",
    "steps",
    "jumps",
)


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def user(client, db):
    user_id = uuid4()
    db.add(User(id=user_id, auth_id=str(uuid4()), email=f"{uuid4()}@example.com", password_hash="x"))
    db.commit()
    client.app.dependency_overrides[deps.get_current_user] = lambda: SimpleNamespace(id=user_id)
    return user_id


@pytest.fixture
def exercises(db):
    """A Treadmill-like cardio exercise, a time-only one and a strength one."""
    muscle_id = uuid4()
    db.add(Muscle(id=muscle_id, name=f"muscle-{uuid4()}"))
    db.flush()
    ids = {"treadmill": uuid4(), "hiit": uuid4(), "bench": uuid4()}
    db.add_all(
        [
            Exercise(id=ids["treadmill"], name=f"treadmill-{uuid4()}", muscle_id=muscle_id, rest_time=0,
                     exercise_type="timer", cardio_fields=["incline", "speed"]),
            Exercise(id=ids["hiit"], name=f"hiit-{uuid4()}", muscle_id=muscle_id, rest_time=0,
                     exercise_type="timer", cardio_fields=[]),
            Exercise(id=ids["bench"], name=f"bench-{uuid4()}", muscle_id=muscle_id, rest_time=90,
                     exercise_type="weighted"),
        ]
    )
    db.commit()
    return ids


def _start(client, exercise_id):
    session_id = client.post("/workouts", json={"split_id": None}).json()["id"]
    response = client.post(f"/workouts/{session_id}/exercises", json={"exercise_id": str(exercise_id), "order_index": 0})
    assert response.status_code == 201
    return session_id, response.json()["id"]


def _sets(client, session_id):
    return client.get(f"/workouts/{session_id}").json()["exercises"][0]["sets"]


def _assert_validation_error(response):
    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_exercises_return_cardio_fields(client, user, exercises):
    by_id = {item["id"]: item for item in client.get("/exercises").json()}
    assert by_id[str(exercises["treadmill"])]["cardio_fields"] == ["incline", "speed"]
    assert by_id[str(exercises["hiit"])]["cardio_fields"] == []
    assert by_id[str(exercises["bench"])]["cardio_fields"] is None


def test_treadmill_set_created_unfinished_then_completed(client, user, exercises):
    session_id, workout_exercise_id = _start(client, exercises["treadmill"])

    created = client.post(
        f"/workout-exercises/{workout_exercise_id}/sets",
        json={"set_number": 2, "set_type": "standard", "target_reps": 1200, "completed": False,
              "incline_value": 12, "incline_unit": "percent", "speed_kmh": 5.5},
    )
    assert created.status_code == 201, created.text
    set_id = created.json()["id"]

    reloaded = _sets(client, session_id)[0]
    assert reloaded["completed"] is False
    assert reloaded["target_reps"] == 1200
    assert (reloaded["incline_value"], reloaded["incline_unit"], reloaded["speed_kmh"]) == (12, "percent", 5.5)
    assert reloaded["duration_seconds"] is None and reloaded["actual_reps"] is None

    completed = client.patch(
        f"/sets/{set_id}",
        json={"completed": True, "completed_at": "2026-08-04T18:25:00Z", "duration_seconds": 1200},
    )
    assert completed.status_code == 200, completed.text
    body = completed.json()
    assert body["actual_reps"] == 1200
    assert body["duration_seconds"] == 1200
    assert body["actual_weight"] is None
    assert body["completed"] is True and body["completed_at"] is not None
    assert (body["incline_value"], body["incline_unit"], body["speed_kmh"]) == (12, "percent", 5.5)

    history = client.get(f"/exercises/{exercises['treadmill']}/history").json()
    assert history[0]["sets"] == [
        {"set_number": 2, "set_type": "standard", "actual_weight": None, "actual_reps": 1200, "actual_rir": None,
         "duration_seconds": 1200, "incline_value": 12.0, "incline_unit": "percent", "speed_kmh": 5.5,
         "distance_m": None, "elevation_gain_m": None, "resistance": None, "level": None,
         "cadence_rpm": None, "floors": None, "steps": None, "jumps": None}
    ]
    last = client.get(f"/exercises/{exercises['treadmill']}/last-set").json()
    assert last["actual_reps"] == 1200 and last["actual_weight"] is None


def test_cleared_speed_stays_null_and_zero_incline_stays_zero(client, user, exercises, db):
    session_id, workout_exercise_id = _start(client, exercises["treadmill"])
    set_id = client.post(
        f"/workout-exercises/{workout_exercise_id}/sets",
        json={"set_number": 1, "incline_value": 3, "incline_unit": "degrees", "speed_kmh": 6},
    ).json()["id"]

    response = client.patch(f"/sets/{set_id}", json={"speed_kmh": None, "incline_value": 0})
    assert response.status_code == 200, response.text
    assert response.json()["speed_kmh"] is None
    assert response.json()["incline_value"] == 0
    assert response.json()["incline_unit"] == "degrees"

    client.patch(f"/sets/{set_id}", json={"completed": True, "duration_seconds": 300})
    reloaded = _sets(client, session_id)[0]
    assert reloaded["speed_kmh"] is None
    assert reloaded["incline_value"] == 0 and reloaded["incline_value"] is not None

    stored = db.get(WorkoutSet, set_id)
    assert stored.speed_kmh is None and stored.incline_value == 0


def test_decimals_are_stored_exactly_and_returned_as_numbers(client, user, exercises):
    _, workout_exercise_id = _start(client, exercises["treadmill"])
    response = client.post(
        f"/workout-exercises/{workout_exercise_id}/sets",
        json={"set_number": 1, "incline_value": 0.1, "incline_unit": "percent", "speed_kmh": 12.35},
    )
    assert response.json()["incline_value"] == 0.1
    assert response.json()["speed_kmh"] == 12.35
    assert '"speed_kmh":12.35' in response.text


def test_completing_a_cardio_set_without_time_fails(client, user, exercises):
    session_id, workout_exercise_id = _start(client, exercises["treadmill"])
    _assert_validation_error(
        client.post(f"/workout-exercises/{workout_exercise_id}/sets", json={"set_number": 1, "completed": True})
    )
    set_id = client.post(
        f"/workout-exercises/{workout_exercise_id}/sets", json={"set_number": 1, "target_reps": 600}
    ).json()["id"]
    _assert_validation_error(client.patch(f"/sets/{set_id}", json={"completed": True}))
    _assert_validation_error(client.patch(f"/sets/{set_id}", json={"completed": True, "duration_seconds": None}))
    assert _sets(client, session_id)[0]["completed"] is False


def test_old_cardio_set_with_only_actual_reps(client, user, exercises):
    session_id, workout_exercise_id = _start(client, exercises["treadmill"])
    created = client.post(
        f"/workout-exercises/{workout_exercise_id}/sets",
        json={"set_number": 1, "actual_reps": 900, "actual_weight": 0, "completed": False},
    )
    assert created.status_code == 201, created.text
    set_id = created.json()["id"]

    completed = client.patch(f"/sets/{set_id}", json={"completed": True})
    assert completed.status_code == 200, completed.text
    assert completed.json()["actual_reps"] == 900
    assert completed.json()["duration_seconds"] is None

    history = client.get(f"/exercises/{exercises['treadmill']}/history").json()
    assert [s["actual_reps"] for s in history[0]["sets"]] == [900]
    assert history[0]["sets"][0]["duration_seconds"] is None


def test_older_client_reps_keep_an_existing_duration_in_step(client, user, exercises):
    _, workout_exercise_id = _start(client, exercises["hiit"])
    set_id = client.post(
        f"/workout-exercises/{workout_exercise_id}/sets",
        json={"set_number": 1, "duration_seconds": 600, "completed": True},
    ).json()["id"]
    response = client.patch(f"/sets/{set_id}", json={"actual_reps": 660, "actual_weight": 0})
    assert response.json()["duration_seconds"] == 660 and response.json()["actual_reps"] == 660

    both = client.patch(f"/sets/{set_id}", json={"actual_reps": 1, "duration_seconds": 700})
    assert both.json()["duration_seconds"] == 700 and both.json()["actual_reps"] == 700


def test_rules_reject_metrics_the_exercise_does_not_track(client, user, exercises):
    _, treadmill_we = _start(client, exercises["treadmill"])
    _, bench_we = _start(client, exercises["bench"])
    _assert_validation_error(
        client.post(f"/workout-exercises/{treadmill_we}/sets", json={"set_number": 1, "distance_m": 400})
    )
    _assert_validation_error(
        client.post(f"/workout-exercises/{treadmill_we}/sets", json={"set_number": 1, "incline_value": 2})
    )
    _assert_validation_error(
        client.post(f"/workout-exercises/{bench_we}/sets", json={"set_number": 1, "duration_seconds": 60})
    )
    set_id = client.post(
        f"/workout-exercises/{treadmill_we}/sets",
        json={"set_number": 1, "incline_value": 2, "incline_unit": "percent"},
    ).json()["id"]
    _assert_validation_error(client.patch(f"/sets/{set_id}", json={"incline_unit": None}))


def test_strength_set_requests_behave_as_before(client, user, exercises):
    session_id, workout_exercise_id = _start(client, exercises["bench"])
    created = client.post(
        f"/workout-exercises/{workout_exercise_id}/sets",
        json={"set_number": 1, "set_type": "warmup", "target_weight": 60, "target_reps": 8, "completed": False},
    )
    assert created.status_code == 201
    set_id = created.json()["id"]
    assert created.json()["actual_reps"] is None

    completed = client.patch(
        f"/sets/{set_id}", json={"actual_weight": 62.5, "actual_reps": 8, "actual_rir": 2, "completed": True}
    )
    assert completed.status_code == 200
    body = completed.json()
    assert (body["actual_weight"], body["actual_reps"], body["actual_rir"], body["completed"]) == (62.5, 8, 2, True)
    assert all(body[key] is None for key in CARDIO_KEYS)

    # A strength set may be completed with no reps, exactly as before.
    other = client.post(
        f"/workout-exercises/{workout_exercise_id}/sets", json={"set_number": 2, "completed": True}
    )
    assert other.status_code == 201

    # Explicit nulls for the cardio fields are harmless and do not touch actual_reps.
    nulls = client.patch(f"/sets/{set_id}", json={"duration_seconds": None, "speed_kmh": None})
    assert nulls.status_code == 200 and nulls.json()["actual_reps"] == 8

    assert client.post(f"/workout-exercises/{workout_exercise_id}/sets", json={"set_number": 1}).status_code == 409
    assert client.delete(f"/sets/{set_id}").status_code == 204
    assert [s["set_number"] for s in _sets(client, session_id)] == [2]


def test_unfinished_sets_do_not_count_in_history_or_last_set(client, user, exercises):
    _, workout_exercise_id = _start(client, exercises["treadmill"])
    client.post(
        f"/workout-exercises/{workout_exercise_id}/sets",
        json={"set_number": 1, "target_reps": 1200, "speed_kmh": 5},
    )
    assert client.get(f"/exercises/{exercises['treadmill']}/history").json() == []
    assert client.get(f"/exercises/{exercises['treadmill']}/last-set").status_code == 204

    client.post(
        f"/workout-exercises/{workout_exercise_id}/sets",
        json={"set_number": 2, "duration_seconds": 300, "completed": True},
    )
    history = client.get(f"/exercises/{exercises['treadmill']}/history").json()
    assert [s["set_number"] for s in history[0]["sets"]] == [2]


def test_deleting_a_workout_deletes_its_cardio_sets(client, user, exercises, db):
    session_id, workout_exercise_id = _start(client, exercises["treadmill"])
    set_id = client.post(
        f"/workout-exercises/{workout_exercise_id}/sets",
        json={"set_number": 1, "duration_seconds": 300, "speed_kmh": 5, "completed": True},
    ).json()["id"]

    assert client.delete(f"/workouts/{session_id}").status_code == 204
    db.expire_all()
    assert db.get(WorkoutSet, set_id) is None
    db.rollback()  # return the connection: the app's pool may hold only one
    assert client.get(f"/exercises/{exercises['treadmill']}/history").json() == []
