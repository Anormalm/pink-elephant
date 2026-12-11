"""Provider-agnostic benchmark for correction-induced error reification."""

from .config import BenchmarkConfig, Condition, Scenario
from .runner import BenchmarkRunner

__all__ = ["BenchmarkConfig", "BenchmarkRunner", "Condition", "Scenario"]
__version__ = "0.2.0"
