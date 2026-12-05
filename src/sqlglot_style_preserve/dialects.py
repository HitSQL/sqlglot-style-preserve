"""Dialect registry shared by transpilation and detection."""

DATABASE_MAP = {
    "Athena": "athena",
    "BigQuery": "bigquery",
    "ClickHouse": "clickhouse",
    "Databricks": "databricks",
    "Doris": "doris",
    "Drill": "drill",
    "DuckDB": "duckdb",
    "Hive": "hive",
    "MySQL": "mysql",
    "Oracle": "oracle",
    "Postgres": "postgres",
    "Presto": "presto",
    "PRQL": "prql",
    "Redshift": "redshift",
    "Snowflake": "snowflake",
    "Spark": "spark",
    "Spark2": "spark2",
    "SQLite": "sqlite",
    "StarRocks": "starrocks",
    "Tableau": "tableau",
    "Teradata": "teradata",
    "Trino": "trino",
    "TSQL": "tsql",
}

SUPPORTED_DIALECTS = tuple(DATABASE_MAP.values())

_LABELS = {value: label for label, value in DATABASE_MAP.items()}


def dialect_label(dialect):
    if dialect is None:
        return "Generic SQL"
    return _LABELS.get(dialect, dialect)


def get_dialects():
    return [{"label": label, "value": value} for label, value in DATABASE_MAP.items()]
