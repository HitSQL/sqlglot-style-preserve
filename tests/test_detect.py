import unittest

from sqlglot_style_preserve import detect


def candidate_dialects(result) -> list:
    return [candidate.dialect for candidate in result.candidates]


class TestDialectDetector(unittest.TestCase):
    def test_generic_sql(self):
        result = detect('select a from t')
        self.assertEqual(result.status, 'generic')
        self.assertIsNone(result.dialect)
        self.assertEqual(result.label, 'Generic SQL')

    def test_empty_sql(self):
        result = detect('   ')
        self.assertEqual(result.status, 'unknown')
        self.assertIsNone(result.dialect)

    def test_tsql_markers_are_detected(self):
        result = detect('select top 10 [user id] from users')
        self.assertEqual(result.status, 'detected')
        self.assertEqual(result.dialect, 'tsql')
        self.assertEqual(result.label, 'TSQL')

    def test_clickhouse_function_is_detected(self):
        result = detect('select uniq(user_id) from events')
        self.assertEqual(result.status, 'detected')
        self.assertEqual(result.dialect, 'clickhouse')

    def test_hive_and_spark_are_ambiguous(self):
        result = detect(
            'select user_id from events lateral view explode(tags) t as tag'
        )
        self.assertEqual(result.status, 'ambiguous')
        self.assertIsNone(result.dialect)
        self.assertIn('hive', candidate_dialects(result))
        self.assertIn('spark', candidate_dialects(result))

    def test_backtick_identifiers_are_ambiguous(self):
        result = detect('select `a` from t')
        self.assertEqual(result.status, 'ambiguous')
        candidates = candidate_dialects(result)
        self.assertIn('hive', candidates)
        self.assertIn('mysql', candidates)
        self.assertIn('bigquery', candidates)

    def test_postgres_cast_is_ambiguous(self):
        result = detect('select a::int from t')
        self.assertEqual(result.status, 'ambiguous')
        candidates = candidate_dialects(result)
        self.assertIn('postgres', candidates)
        self.assertIn('duckdb', candidates)

    def test_array_subscript_is_ambiguous(self):
        result = detect('select event_names[0] from events')
        self.assertEqual(result.status, 'ambiguous')
        candidates = candidate_dialects(result)
        self.assertIn('hive', candidates)
        self.assertIn('spark', candidates)

    def test_marker_inside_string_is_ignored(self):
        result = detect("select 'top 10 [user id]' as note from users")
        self.assertEqual(result.status, 'generic')

    def test_invalid_sql_is_unknown(self):
        result = detect('select from')
        self.assertEqual(result.status, 'unknown')
        self.assertIsNone(result.dialect)

    def test_detection_result_is_frozen_dataclass(self):
        result = detect('select top 10 [user id] from users')
        self.assertEqual(result.label, 'TSQL')
        self.assertGreaterEqual(result.confidence, 0.5)
        self.assertEqual(len(result.candidates), 1)
        self.assertEqual(result.candidates[0].dialect, 'tsql')


if __name__ == "__main__":
    unittest.main()
