from enum import StrEnum


class ExerciseType(StrEnum):
    BODY_WEIGHT = "body_weight"
    WEIGHTED = "weighted"
    NEGATIVE = "negative"
    TIMER = "timer"

class CardioField(StrEnum):
    INCLINE = "incline"
    SPEED = "speed"
    DISTANCE = "distance"
    ELEVATION_GAIN = "elevation_gain"
    RESISTANCE = "resistance"
    LEVEL = "level"
    CADENCE = "cadence"
    FLOORS = "floors"
    STEPS = "steps"
    JUMPS = "jumps"


# The set columns each cardio field fills in. duration_seconds is always allowed on cardio.
CARDIO_FIELD_COLUMNS: dict[CardioField, tuple[str, ...]] = {
    CardioField.INCLINE: ("incline_value", "incline_unit"),
    CardioField.SPEED: ("speed_kmh",),
    CardioField.DISTANCE: ("distance_m",),
    CardioField.ELEVATION_GAIN: ("elevation_gain_m",),
    CardioField.RESISTANCE: ("resistance",),
    CardioField.LEVEL: ("level",),
    CardioField.CADENCE: ("cadence_rpm",),
    CardioField.FLOORS: ("floors",),
    CardioField.STEPS: ("steps",),
    CardioField.JUMPS: ("jumps",),
}
