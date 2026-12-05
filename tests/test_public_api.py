import unittest

from sqlglot_style_preserve import (
    DetectionError,
    TranspileError,
    detect,
    get_dialects,
    transpile,
)


class TestPublicApi(unittest.TestCase):
    def test_transpile_auto_detects_tsql(self):
        result = transpile("select top 10 [user id] from users", write="presto")
        self.assertIn("LIMIT 10", result)

    def test_transpile_preserves_comment(self):
        result = transpile(
            "select a, b from t order by a, b -- comment",
            read="hive",
            write="presto",
        )
        self.assertEqual(
            result,
            "select a, b from t order by a NULLS FIRST, b NULLS FIRST -- comment",
        )

    def test_transpile_generic_sql(self):
        result = transpile(
            "select plan, count(*) as users from accounts group by plan order by users desc -- keep",
            write="presto",
        )
        self.assertIn("-- keep", result)

    def test_transpile_ambiguous_raises_detection_error(self):
        with self.assertRaises(DetectionError):
            transpile(
                "select user_id from events lateral view explode(tags) t as tag",
                write="presto",
            )

    def test_transpile_parse_error_raises_transpile_error(self):
        with self.assertRaises(TranspileError):
            transpile("select from", read="hive", write="presto")

    def test_transpile_empty_sql_returns_empty_string(self):
        self.assertEqual(transpile("", read="auto", write="presto"), "")

    def test_detect_returns_dataclass(self):
        result = detect("select uniq(user_id) from events")
        self.assertEqual(result.status, "detected")
        self.assertEqual(result.dialect, "clickhouse")
        self.assertEqual(result.label, "ClickHouse")

    def test_get_dialects_returns_23_entries(self):
        dialects = get_dialects()
        self.assertEqual(len(dialects), 23)
        self.assertIn({"label": "Hive", "value": "hive"}, dialects)


if __name__ == "__main__":
    unittest.main()
