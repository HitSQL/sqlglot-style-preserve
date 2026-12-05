"""Heuristic SQL dialect detection built on sqlglot tokenizers."""

import re
from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional

import sqlglot
from sqlglot import Tokenizer
from sqlglot.errors import ErrorLevel
from sqlglot.tokens import TokenType

from .dialects import DATABASE_MAP, dialect_label


STRING_TOKEN_TYPES = frozenset((
    TokenType.STRING,
    TokenType.RAW_STRING,
    TokenType.NATIONAL_STRING,
    TokenType.HEX_STRING,
    TokenType.BIT_STRING,
    TokenType.BYTE_STRING,
    TokenType.UNICODE_STRING,
    TokenType.HEREDOC_STRING,
    TokenType.FIXEDSTRING,
))

Status = Literal["detected", "generic", "ambiguous", "unknown"]


@dataclass(frozen=True)
class Candidate:
    dialect: str
    label: Optional[str]
    confidence: float
    reasons: List[str]


@dataclass(frozen=True)
class DetectionResult:
    status: Status
    dialect: Optional[str]
    label: Optional[str]
    confidence: float
    candidates: List[Candidate] = field(default_factory=list)
    reason: str = ""


@dataclass(frozen=True)
class _DialectMarker:
    name: str
    pattern: re.Pattern
    weights: Dict[str, float]


MARKERS = (
    _DialectMarker('TOP', re.compile(r'\btop\s+\d+\b', re.IGNORECASE), {'tsql': 4}),
    _DialectMarker('bracket identifiers', re.compile(r'\[\s*[a-z_][^\]]*\]', re.IGNORECASE), {'tsql': 3}),
    _DialectMarker('GO batch separator', re.compile(r'(?m)^\s*go\s*$', re.IGNORECASE), {'tsql': 5}),
    _DialectMarker('CROSS APPLY', re.compile(r'\bcross\s+apply\b|\bouter\s+apply\b', re.IGNORECASE), {'tsql': 4}),
    _DialectMarker('NVARCHAR/IDENTITY', re.compile(r'\bnvarchar\b|\bidentity\s*\(', re.IGNORECASE), {'tsql': 2}),
    _DialectMarker('PREWHERE', re.compile(r'\bprewhere\b', re.IGNORECASE), {'clickhouse': 5}),
    _DialectMarker('SETTINGS', re.compile(r'\bsettings\s+\w+\s*=', re.IGNORECASE), {'clickhouse': 4}),
    _DialectMarker('FORMAT', re.compile(r'\bformat\s+(json|csv|tsv)\b', re.IGNORECASE), {'clickhouse': 3}),
    _DialectMarker('ClickHouse functions', re.compile(r'\bargmax\b|\bargmin\b|\buniq\b|\btodatetime\b', re.IGNORECASE), {'clickhouse': 3}),
    _DialectMarker('LATERAL VIEW/explode', re.compile(r'\blateral\s+view\b|\bexplode\s*\(', re.IGNORECASE), {'hive': 3, 'spark': 3}),
    _DialectMarker('DISTRIBUTE/SORT/CLUSTER BY', re.compile(r'\bdistribute\s+by\b|\bsort\s+by\b|\bcluster\s+by\b', re.IGNORECASE), {'hive': 2, 'spark': 2}),
    _DialectMarker('INSERT OVERWRITE', re.compile(r'\binsert\s+overwrite\b', re.IGNORECASE), {'hive': 2, 'spark': 2}),
    _DialectMarker('QUALIFY', re.compile(r'\bqualify\b', re.IGNORECASE), {'snowflake': 3, 'bigquery': 2, 'teradata': 1, 'duckdb': 1}),
    _DialectMarker('SAFE_CAST/STRUCT<', re.compile(r'\bsafe_cast\b|\bstruct\s*<|\barray\s*<', re.IGNORECASE), {'bigquery': 3}),
    _DialectMarker('UNNEST', re.compile(r'\bunnest\s*\(', re.IGNORECASE), {'bigquery': 2, 'postgres': 1, 'duckdb': 1, 'presto': 1, 'trino': 1, 'athena': 1}),
    _DialectMarker('ILIKE', re.compile(r'\bilike\b', re.IGNORECASE), {'postgres': 2, 'snowflake': 1, 'duckdb': 1, 'redshift': 1}),
    _DialectMarker(':: cast', re.compile(r'::'), {'postgres': 2, 'duckdb': 2, 'snowflake': 1, 'redshift': 1}),
    _DialectMarker('RETURNING', re.compile(r'\breturning\b', re.IGNORECASE), {'postgres': 2, 'sqlite': 1, 'duckdb': 1}),
    _DialectMarker('AUTO_INCREMENT/ENGINE', re.compile(r'\bauto_increment\b|\bengine\s*=', re.IGNORECASE), {'mysql': 3}),
    _DialectMarker('UNSIGNED', re.compile(r'\bunsigned\b', re.IGNORECASE), {'mysql': 2}),
    _DialectMarker('STRAIGHT_JOIN', re.compile(r'\bstraight_join\b', re.IGNORECASE), {'mysql': 4}),
    _DialectMarker('CONNECT BY/ROWNUM', re.compile(r'\bconnect\s+by\b|\brownum\b', re.IGNORECASE), {'oracle': 4}),
    _DialectMarker('NVL/DUAL', re.compile(r'\bnvl\s*\(|\bdual\b', re.IGNORECASE), {'oracle': 2}),
    _DialectMarker('backtick identifiers', re.compile(r'`[^`]+`'), {'hive': 2, 'spark': 2, 'mysql': 2, 'bigquery': 2, 'clickhouse': 1, 'sqlite': 1}),
    _DialectMarker('array subscript', re.compile(r'\b[a-z_]\w*\s*\[\s*\d+\s*\]', re.IGNORECASE), {'hive': 1, 'spark': 1, 'bigquery': 1}),
)


def _code_view(sql: str) -> str:
    try:
        tokens = Tokenizer(dialect='hive').tokenize(sql)
        code = ' '.join(
            sql[token.start:token.end + 1]
            for token in tokens
            if token.token_type not in STRING_TOKEN_TYPES
        )
    except Exception:
        code = sql

    return re.sub(r'(?m)#[^\n]*', ' ', code)


def _parse_ok(sql: str, dialect: Optional[str]) -> bool:
    try:
        sqlglot.parse_one(sql, read=dialect, error_level=ErrorLevel.RAISE)
        return True
    except Exception:
        return False


def _candidate(dialect: str, score: float, reasons: List[str]) -> Candidate:
    return Candidate(
        dialect=dialect,
        label=dialect_label(dialect),
        confidence=round(min(0.95, 0.4 + score * 0.05), 2),
        reasons=reasons,
    )


def _detected(dialect: str, score: float, reasons: List[str], reason: str) -> DetectionResult:
    return DetectionResult(
        status='detected',
        dialect=dialect,
        label=dialect_label(dialect),
        confidence=round(min(0.99, 0.55 + score * 0.05), 2),
        candidates=[_candidate(dialect, score, reasons)],
        reason=reason,
    )


def detect(sql: str) -> DetectionResult:
    """Guess the dialect of ``sql`` using weighted markers plus parse checks."""
    if not sql or not sql.strip():
        return DetectionResult(
            status='unknown',
            dialect=None,
            label=None,
            confidence=0.0,
            reason='SQL is empty.',
        )

    code = _code_view(sql)
    scores: Dict[str, float] = {}
    reasons: Dict[str, List[str]] = {}

    for marker in MARKERS:
        if marker.pattern.search(code):
            for dialect, weight in marker.weights.items():
                scores[dialect] = scores.get(dialect, 0.0) + weight
                reasons.setdefault(dialect, []).append(marker.name)

    generic_ok = _parse_ok(sql, None)

    if not scores:
        if generic_ok:
            return DetectionResult(
                status='generic',
                dialect=None,
                label='Generic SQL',
                confidence=0.6,
                reason='No dialect-specific markers were found; using generic SQL.',
            )

        parsed = [dialect for dialect in DATABASE_MAP.values() if _parse_ok(sql, dialect)]
        if len(parsed) == 1:
            dialect = parsed[0]
            return _detected(
                dialect,
                1.0,
                [],
                f'Only {dialect_label(dialect)} accepted this SQL.',
            )

        return DetectionResult(
            status='unknown',
            dialect=None,
            label=None,
            confidence=0.0,
            reason='No dialect-specific markers were found and no dialect could parse this SQL.',
        )

    parsed = [dialect for dialect in scores if _parse_ok(sql, dialect)]
    if not parsed:
        return DetectionResult(
            status='unknown',
            dialect=None,
            label=None,
            confidence=0.0,
            reason='Dialect-specific markers were found, but no matching dialect accepted the SQL.',
        )

    parsed.sort(key=lambda dialect: (-scores[dialect], dialect_label(dialect) or dialect))
    top = parsed[0]
    top_score = scores[top]
    second_score = scores.get(parsed[1], 0.0) if len(parsed) > 1 else 0.0
    is_confident = len(parsed) == 1 or (top_score >= 4 and top_score - second_score >= 2)

    if is_confident:
        return _detected(
            top,
            top_score,
            reasons[top],
            f"Matched {', '.join(reasons[top])}.",
        )

    return DetectionResult(
        status='ambiguous',
        dialect=None,
        label=None,
        confidence=round(min(0.9, 0.4 + top_score * 0.05), 2),
        candidates=[_candidate(dialect, scores[dialect], reasons[dialect]) for dialect in parsed],
        reason='This SQL matches more than one dialect; choose the source dialect explicitly.',
    )
