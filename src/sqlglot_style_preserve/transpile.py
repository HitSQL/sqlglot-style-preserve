"""Format-preserving transpilation.

sqlglot rewrites whitespace and drops comments when it transpiles. This
module merges sqlglot's dialect translation back onto the original SQL so
that indentation, spacing, and comments survive.
"""

from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import List, Tuple

import sqlglot
from sqlglot import Tokenizer
from sqlglot.errors import SqlglotError
from sqlglot.tokens import Token, TokenType

from .detect import detect
from .errors import DetectionError, TranspileError

_IDENTIFIER_TYPES = frozenset((TokenType.VAR, TokenType.IDENTIFIER))
_LITERAL_TYPES = frozenset((
    TokenType.BIT_STRING,
    TokenType.BYTE_STRING,
    TokenType.FIXEDSTRING,
    TokenType.HEREDOC_STRING,
    TokenType.HEX_STRING,
    TokenType.NATIONAL_STRING,
    TokenType.NUMBER,
    TokenType.RAW_STRING,
    TokenType.STRING,
    TokenType.UNICODE_STRING,
))
_QUOTE_CHARS = frozenset(('"', '`', '['))


@dataclass(frozen=True)
class TokenItem:
    key: Tuple
    raw: str
    start: int
    end: int
    lead: str


def _semantic_key(token: Token, raw: str) -> Tuple:
    token_type = token.token_type
    if token_type in _IDENTIFIER_TYPES:
        if raw and raw[0] in _QUOTE_CHARS:
            return ("identifier", raw[0], raw[1:-1])
        return ("identifier", "", raw.casefold())
    if token_type in _LITERAL_TYPES:
        return ("literal", token_type.name, raw)
    return (token_type.name, "")


def _token_stream(sql: str, dialect: str) -> Tuple[List[TokenItem], str]:
    tokens = Tokenizer(dialect=dialect).tokenize(sql)
    items = []
    prev = 0
    for token in tokens:
        raw = sql[token.start:token.end + 1]
        items.append(TokenItem(
            key=_semantic_key(token, raw),
            raw=raw,
            start=token.start,
            end=token.end,
            lead=sql[prev:token.start],
        ))
        prev = token.end + 1
    return items, sql[prev:]


def _token_keys(sql: str, dialect: str) -> List[Tuple]:
    stream, _ = _token_stream(sql, dialect)
    return [item.key for item in stream]


def _needs_space(prev_char: str, next_char: str) -> bool:
    if not prev_char:
        return False
    if prev_char in " \n\t\r(.[":
        return False
    if next_char in " \n\t\r,)]};.":
        return False
    return True


def _comment_trivia(lead: str) -> str:
    return lead if any(not char.isspace() for char in lead) else ""


def _render_patch(read_stream: List[TokenItem], write_stream: List[TokenItem],
                  write_sql: str, ops, read_tail: str) -> str:
    out = []
    for tag, i1, i2, j1, j2 in ops:
        if tag == "equal":
            for item in read_stream[i1:i2]:
                out.append(item.lead)
                out.append(item.raw)
        elif tag == "delete":
            for item in read_stream[i1:i2]:
                out.append(_comment_trivia(item.lead))
        else:
            if tag == "replace":
                out.append(read_stream[i1].lead)
            segment = write_sql[write_stream[j1].start:write_stream[j2 - 1].end + 1]
            if out and _needs_space(out[-1][-1:], segment[:1]):
                out.append(" ")
            out.append(segment)
    out.append(read_tail)
    return "".join(out)


def customized_transpile(input_sql: str, input_dialect: str,
                         output_sql: str, output_dialect: str) -> str:
    """Merge ``output_sql`` (sqlglot's result) back onto ``input_sql`` styling."""
    read_stream, read_tail = _token_stream(input_sql, input_dialect)
    write_stream, _ = _token_stream(output_sql, output_dialect)

    matcher = SequenceMatcher(
        None,
        [item.key for item in read_stream],
        [item.key for item in write_stream],
        autojunk=False,
    )
    merged = _render_patch(read_stream, write_stream, output_sql,
                           matcher.get_opcodes(), read_tail)

    if _token_keys(merged, output_dialect) != [item.key for item in write_stream]:
        return output_sql
    return merged


_AUTO_READS = (None, "", "auto")


def transpile(sql: str, read: str = "auto", write: str = "trino",
              pretty: bool = True) -> str:
    """Transpile ``sql`` from dialect ``read`` to ``write``, preserving style.

    With ``read="auto"`` the source dialect is detected first; raises
    :class:`DetectionError` when it cannot be determined unambiguously.
    """
    if not sql or not sql.strip():
        return ""

    if read in _AUTO_READS:
        detection = detect(sql)
        if detection.status == "detected":
            read = detection.dialect
        elif detection.status == "generic":
            read = None
        else:
            raise DetectionError(detection.reason)

    try:
        output_sql = sqlglot.transpile(sql, read=read, write=write, pretty=pretty)[0]
        return customized_transpile(sql, read, output_sql, write)
    except (SqlglotError, ValueError) as exc:
        raise TranspileError(str(exc)) from exc
