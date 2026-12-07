"""Mapping between DeviceState rows (is_on, value) and the canonical device dictionaries."""
from app.core.constants import DEVICE_VALUE_FIELD


def state_to_dict(name: str, is_on: bool, value: float) -> dict:
    if name == "servo":
        return {"angle": int(round(value))}
    out: dict = {"is_on": bool(is_on)}
    field = DEVICE_VALUE_FIELD[name]
    if field:
        out[field] = int(round(value))
    return out


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def normalize(name: str, requested: dict, current_is_on: bool, current_value: float) -> tuple[bool, float]:
    """Merge a partial request into the current state and return the new (is_on, value)."""
    if name == "servo":
        angle = requested.get("angle")
        angle = current_value if angle is None else _clamp(int(round(float(angle))), 0, 180)
        return angle > 0, float(angle)

    is_on_req = requested.get("is_on")
    if name == "water_pump":
        return (current_is_on if is_on_req is None else bool(is_on_req)), 0.0

    field = DEVICE_VALUE_FIELD[name]  # fan -> speed, grow_light -> intensity
    val_req = requested.get(field)
    if val_req is not None:
        val = _clamp(int(round(float(val_req))), 0, 100)
        is_on = val > 0 if is_on_req is None else (bool(is_on_req) and val > 0)
        return is_on, float(val if is_on else 0)
    is_on = current_is_on if is_on_req is None else bool(is_on_req)
    if not is_on:
        return False, 0.0
    return True, float(current_value if current_value > 0 else 100)
