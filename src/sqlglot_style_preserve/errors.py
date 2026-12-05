class SqlglotStylePreserveError(Exception):
    """Base class for all sqlglot-style-preserve errors."""


class TranspileError(SqlglotStylePreserveError):
    """Raised when SQL cannot be transpiled."""


class DetectionError(SqlglotStylePreserveError):
    """Raised when the source dialect cannot be determined automatically."""
