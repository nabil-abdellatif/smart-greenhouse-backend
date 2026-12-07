"""Factories used by the backend. MEMBER 4: return your controller / predictor here."""
from app.control.base import Controller, Predictor
from app.control.controller import ThresholdHysteresisController
from app.control.predictor import LinearTrendPredictor


def get_controller() -> Controller:
    return ThresholdHysteresisController()


def get_predictor() -> Predictor:
    return LinearTrendPredictor()
