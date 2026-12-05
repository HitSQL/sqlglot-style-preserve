"""Format-preserving SQL dialect transpilation, built on sqlglot."""

from .detect import Candidate, DetectionResult, detect
from .dialects import SUPPORTED_DIALECTS, dialect_label, get_dialects
from .errors import DetectionError, SqlglotStylePreserveError, TranspileError
from .transpile import customized_transpile, transpile

__version__ = "0.1.0"

__all__ = [
    "Candidate",
    "DetectionError",
    "DetectionResult",
    "SUPPORTED_DIALECTS",
    "SqlglotStylePreserveError",
    "TranspileError",
    "customized_transpile",
    "detect",
    "dialect_label",
    "get_dialects",
    "transpile",
]
