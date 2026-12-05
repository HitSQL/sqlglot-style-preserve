# sqlglot-style-preserve

Format-preserving SQL dialect transpilation, built on [sqlglot](https://github.com/tobymao/sqlglot).

sqlglot transpiles by parsing SQL into an AST and regenerating it. Along the way it rewrites whitespace and **relocates comments**: a line comment at the end of a clause can reappear as a block comment buried in the middle of another clause.

Transpiling Hive to Presto with plain sqlglot:

```sql
-- input
select a, b from tbl order by a, b -- comment

-- sqlglot output: the comment moved and changed shape
SELECT
  a,
  b
FROM tbl
ORDER BY
  a NULLS FIRST,
  b /* comment */ NULLS FIRST
```

`sqlglot-style-preserve` merges sqlglot's dialect translation back onto your original SQL, so comments stay exactly where you wrote them:

```sql
select a, b from tbl order by a NULLS FIRST, b NULLS FIRST -- comment
```

Indentation, spacing, and line breaks survive the trip too. It can also auto-detect the source dialect when you don't know it.

> Unofficial project — not affiliated with Tobiko Data, the maintainers of sqlglot.

## Install

```bash
pip install sqlglot-style-preserve
```

## Python API

```python
from sqlglot_style_preserve import transpile, detect

sql = "select arr[0]  -- first element of array\nfrom t"

transpile(sql, read="hive", write="presto")
# 'select arr[1]  -- first element of array\nfrom t'

transpile("select top 10 [user id] from users", write="trino")
# source dialect auto-detected as TSQL

detect("select uniq(user_id) from events")
# DetectionResult(status='detected', dialect='clickhouse',
#                 label='ClickHouse', confidence=0.7, ...)
```

When detection is ambiguous, `transpile(read="auto")` raises `DetectionError`; call `detect()` to see the candidate dialects, or pass `read` explicitly to proceed.

## CLI

```bash
cat query.sql | sqlglot-style-preserve --from hive --to presto
sqlglot-style-preserve query.sql --to duckdb
sqlglot-style-preserve query.sql --detect
```

## Features

- 23 dialects: Hive, Presto, Trino, Spark, Spark2, Databricks, ClickHouse, TSQL, Postgres, MySQL, Oracle, BigQuery, Snowflake, Redshift, Athena, DuckDB, SQLite, Doris, StarRocks, Drill, Teradata, Tableau, PRQL
- Dialect auto-detection with confidence scoring and ambiguity reporting
- Comments, whitespace, line breaks, and identifier quoting preserved across the transpile
- Semantic equivalence check — falls back to sqlglot's output if the merged result doesn't match

## Limitations

- Relies on sqlglot's tokenizers; exotic dialect syntax may fall back to sqlglot's own formatting
- Dialect detection is heuristic; ambiguous SQL asks for an explicit source dialect

## License

MIT — see LICENSE.
