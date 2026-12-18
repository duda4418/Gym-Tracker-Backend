"""Cardio set metrics: the exercise mapping, request validation and the duration/actual_reps rules."""

import importlib.util
import json
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.exceptions import RequestValidationError

import app.api.dependencies as deps
from app.scripts.seed_upload_data import load_exercise_catalog
from app.services.workout_service import _apply_cardio_rules

BACKEND_DIR = Path(__file__).resolve().parents[2]
EXERCISES_JSON = BACKEND_DIR / "app" / "uploads" / "exercises.json"
MIGRATION = BACKEND_DIR / "alembic" / "versions" / "d4f7a2c9e1b3_add_cardio_set_metrics.py"

# The agreed mapping, by exercise name.
EXPECTED_CARDIO_FIELDS = {
    "Treadmill": ["incline", "speed"],
    "Walking": ["speed", "distance"],
    "Running": ["speed", "distance"],
    "Sprints": ["distance", "speed"],
    "Hiking": ["distance", "elevation_gain"],
    "Cycling": ["resistance", "speed", "distance"],
    "Spinning": ["resistance", "speed", "distance"],
    "Air Bike": ["cadence", "distance"],
    "Elliptical Trainer": ["resistance", "incline"],
    "Rowing Machine": ["resistance", "distance"],
    "Stair Machine (Floors)": ["level", "floors"],
    "Stair Machine (Steps)": ["level", "steps"],
    "Swimming": ["distance"],
    "Skating": ["distance"],
    "Skiing": ["distance"],
    "Snowboarding": ["distance"],
    "Jump Rope": ["jumps"],
    "Aerobics": [],
    "Battle Ropes": [],
    "Boxing": [],
    "Climbing": [],
    "HIIT": [],
}

TREADMILL = ["incline", "speed"]


def _catalog():
    return json.loads(EXERCISES_JSON.read_text(encoding="utf-8"))


def _migration_mapping():
    spec = importlib.util.spec_from_file_location("cardio_migration", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.CARDIO_FIELDS_BY_CATALOG_ID


# ---------- mapping ----------


def test_catalog_maps_all_22_cardio_exercises():
    in_json = {item["name"]: item["cardio_fields"] for item in _catalog() if "cardio_fields" in item}
    assert in_json == EXPECTED_CARDIO_FIELDS
    assert len(in_json) == 22


def test_cardio_fields_migration_matches_catalog():
    in_json = {item["id"]: item["cardio_fields"] for item in _catalog() if "cardio_fields" in item}
    assert _migration_mapping() == in_json


def test_seed_loads_cardio_fields_and_leaves_others_null():
    exercises, _ = load_exercise_catalog()
    by_name = {exercise.name: exercise.cardio_fields for exercise in exercises}
    for name, fields in EXPECTED_CARDIO_FIELDS.items():
        assert by_name[name] == fields
    assert sum(fields is not None for fields in by_name.values()) == 22


# ---------- request validation (400 VALIDATION_ERROR before the service runs) ----------


class _UnreachableService:
    async def create_set(self, *args):
        raise AssertionError("invalid request reached the service")

    async def update_set(self, *args):
        raise AssertionError("invalid request reached the service")


@pytest.mark.parametrize(
    "body",
    [
        {"duration_seconds": 0},
        {"duration_seconds": -5},
        {"duration_seconds": 12.5},
        {"incline_value": -1, "incline_unit": "percent"},
        {"incline_value": 3, "incline_unit": "radians"},
        {"speed_kmh": -0.1},
        {"distance_m": -1},
        {"elevation_gain_m": -1},
        {"resistance": -1},
        {"level": -1},
        {"cadence_rpm": -1},
        {"floors": -1},
        {"steps": -1},
        {"jumps": -1},
        {"steps": 1.5},
    ],
)
def test_invalid_metric_values_are_validation_errors(client, body):
    client.app.dependency_overrides[deps.get_workout_service] = lambda: _UnreachableService()
    for response in (
        client.post(f"/workout-exercises/{uuid4()}/sets", json={"set_number": 1, **body}),
        client.patch(f"/sets/{uuid4()}", json=body),
    ):
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_rule_errors_use_the_validation_error_shape(client):
    class Service:
        async def update_set(self, *args):
            _apply_cardio_rules(None, {}, {"duration_seconds": 30})

    client.app.dependency_overrides[deps.get_workout_service] = lambda: Service()
    response = client.patch(f"/sets/{uuid4()}", json={})
    assert response.status_code == 400
    assert response.json() == {
        "error": {"code": "VALIDATION_ERROR", "message": "duration_seconds is only accepted for cardio exercises"}
    }


# ---------- service rules ----------


def _stored(**values):
    return {"completed": False, "actual_reps": None, "duration_seconds": None, **values}


def test_duration_is_mirrored_to_actual_reps_and_wins():
    changes = {"duration_seconds": 1200, "actual_reps": 5, "completed": True}
    _apply_cardio_rules(TREADMILL, _stored(), changes)
    assert changes["actual_reps"] == 1200


def test_clearing_duration_clears_actual_reps():
    changes = {"duration_seconds": None}
    _apply_cardio_rules(TREADMILL, _stored(duration_seconds=600, actual_reps=600), changes)
    assert changes == {"duration_seconds": None, "actual_reps": None}


def test_old_client_reps_leave_duration_null():
    changes = {"actual_reps": 900, "actual_weight": 0, "completed": True}
    _apply_cardio_rules(TREADMILL, _stored(), changes)
    assert "duration_seconds" not in changes


def test_old_client_reps_update_an_existing_duration():
    changes = {"actual_reps": 900}
    _apply_cardio_rules(TREADMILL, _stored(duration_seconds=600, actual_reps=600), changes)
    assert changes["duration_seconds"] == 900


def test_completed_cardio_set_needs_time():
    with pytest.raises(RequestValidationError):
        _apply_cardio_rules(TREADMILL, _stored(), {"completed": True})
    with pytest.raises(RequestValidationError):
        _apply_cardio_rules(TREADMILL, _stored(actual_reps=0), {"completed": True})
    _apply_cardio_rules(TREADMILL, _stored(actual_reps=1200), {"completed": True})  # older cardio log


def test_unfinished_cardio_set_needs_no_time():
    _apply_cardio_rules(TREADMILL, _stored(), {"target_reps": 1200, "speed_kmh": 5.5})


def test_metric_outside_cardio_fields_is_rejected():
    with pytest.raises(RequestValidationError, match="distance_m is not tracked"):
        _apply_cardio_rules(TREADMILL, _stored(), {"distance_m": 100})
    _apply_cardio_rules(TREADMILL, _stored(), {"distance_m": None})  # null is fine


def test_time_only_cardio_accepts_only_duration():
    _apply_cardio_rules([], _stored(), {"duration_seconds": 60})
    with pytest.raises(RequestValidationError):
        _apply_cardio_rules([], _stored(), {"speed_kmh": 0})


def test_non_cardio_rejects_any_cardio_metric():
    with pytest.raises(RequestValidationError, match="duration_seconds"):
        _apply_cardio_rules(None, {}, {"duration_seconds": 30})
    with pytest.raises(RequestValidationError):
        _apply_cardio_rules(None, {}, {"speed_kmh": 0})


def test_strength_set_is_left_alone():
    changes = {"actual_reps": 8, "actual_weight": 60, "completed": True, "duration_seconds": None}
    _apply_cardio_rules(None, {"actual_reps": 5}, changes)
    assert changes == {"actual_reps": 8, "actual_weight": 60, "completed": True, "duration_seconds": None}


def test_incline_pair_is_checked_after_merge():
    with pytest.raises(RequestValidationError, match="incline_value and incline_unit"):
        _apply_cardio_rules(TREADMILL, _stored(), {"incline_value": 3})
    with pytest.raises(RequestValidationError):
        _apply_cardio_rules(TREADMILL, _stored(incline_value=3, incline_unit="percent"), {"incline_unit": None})
    changes = {"incline_value": 4}
    _apply_cardio_rules(TREADMILL, _stored(incline_value=3, incline_unit="degrees"), changes)
    assert changes == {"incline_value": 4}


def test_incline_unit_is_stored_as_plain_text():
    from app.utils.enums.workouts import InclineUnit

    changes = {"incline_value": 0, "incline_unit": InclineUnit.PERCENT}
    _apply_cardio_rules(TREADMILL, _stored(), changes)
    assert type(changes["incline_unit"]) is str and changes["incline_unit"] == "percent"
    assert changes["incline_value"] == 0
