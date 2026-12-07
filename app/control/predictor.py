"""TEMPORARY predictor: least-squares linear trend extrapolation (pure Python). Replace with Member 4's model."""
from app.core.constants import SENSOR_KEYS, SENSOR_RANGES
from app.core.time import parse_iso

_TREND_EPS = {"temperature": 0.5, "humidity": 2.0, "soil_moisture": 2.0, "light_intensity": 2.0}


class LinearTrendPredictor:
    algorithm = "linear-trend-temporary"

    def __init__(self, horizon_seconds: int = 300, window: int = 60):
        self.horizon_seconds = horizon_seconds
        self.window = window

    def predict(self, history: list[dict]) -> dict:
        pts = history[-self.window:]
        if len(pts) < 3:
            return {}
        t_end = parse_iso(pts[-1]["timestamp"])
        xs = [(parse_iso(p["timestamp"]) - t_end).total_seconds() for p in pts]
        n = len(xs)
        mx = sum(xs) / n
        var = sum((x - mx) ** 2 for x in xs)
        values, trend = {}, {}
        for key in SENSOR_KEYS:
            ys = [float(p[key]) for p in pts]
            my = sum(ys) / n
            slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / var if var > 0 else 0.0
            fitted_now = my + slope * (0.0 - mx)
            lo, hi = SENSOR_RANGES[key]
            values[key] = round(max(lo, min(hi, fitted_now + slope * self.horizon_seconds)), 2)
            change = slope * self.horizon_seconds
            trend[key] = "rising" if change > _TREND_EPS[key] else "falling" if change < -_TREND_EPS[key] else "stable"
        return {
            "horizon_seconds": self.horizon_seconds,
            "values": values,
            "trend": trend,
            "confidence": round(min(1.0, n / self.window), 2),
            "algorithm": self.algorithm,
        }
