"""Factory used by the backend. MEMBER 3: return your engine here."""
from app.simulation.base import SimulationEngine
from app.simulation.engine import TemporarySimulationEngine


def get_simulation_engine() -> SimulationEngine:
    return TemporarySimulationEngine()
