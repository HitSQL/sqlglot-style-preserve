import unittest

import sqlglot

from sqlglot_style_preserve import customized_transpile

HIVE_TO_PRESTO = ("hive", "presto")


def _transpile(input_sql: str, input_dialect: str, output_dialect: str):
    output_sql = sqlglot.transpile(
        input_sql,
        read=input_dialect,
        write=output_dialect,
        pretty=True,
    )[0]
    customized_sql = customized_transpile(
        input_sql, input_dialect, output_sql, output_dialect
    )
    return output_sql, customized_sql


class TestSqlCustomTranspilation(unittest.TestCase):
    def assert_transpile(self, input_sql: str, input_dialect: str,
                         output_dialect: str, expected_sql: str):
        generated_sql, customized_sql = _transpile(
            input_sql, input_dialect, output_dialect
        )
        self.assertEqual(customized_sql, expected_sql)
        self.assertEqual(
            sqlglot.parse_one(customized_sql, read=output_dialect).sql(
                dialect=output_dialect, comments=False
            ),
            sqlglot.parse_one(generated_sql, read=output_dialect).sql(
                dialect=output_dialect, comments=False
            ),
        )

    def assert_hive_to_presto(self, input_sql: str, expected_sql: str):
        input_dialect, output_dialect = HIVE_TO_PRESTO
        self.assert_transpile(
            input_sql, input_dialect, output_dialect, expected_sql
        )

    def test_multiple_space(self):
        self.assert_hive_to_presto("select  arr[0] ", "select  arr[1] ")

    def test_single_line_comment(self):
        self.assert_hive_to_presto(
            "select arr[0]  -- first element of array",
            "select arr[1]  -- first element of array",
        )

    def test_multiple_line_comment(self):
        input_sql = """ 
            /*
            database: dev
            table: student
            columns: id, name, class
            */
            select 
                id, name, class, interest_group[0]
            from dev.student"""
        expected_sql = """ 
            /*
            database: dev
            table: student
            columns: id, name, class
            */
            select 
                id, name, class, interest_group[1]
            from dev.student"""
        self.assert_hive_to_presto(input_sql, expected_sql)

    def test_order_by_two_col(self):
        self.assert_hive_to_presto(
            "select a, b from tbl order by a, b",
            "select a, b from tbl order by a NULLS FIRST, b NULLS FIRST",
        )

    def test_group_by_two_col(self):
        self.assert_hive_to_presto(
            "select arr[0], b from tbl group by arr[0], b",
            "select arr[1], b from tbl group by arr[1], b",
        )

    def test_order_by_multi_col_with_singleline_comment(self):
        self.assert_hive_to_presto(
            "select a, b from tbl order by a, b -- comment",
            "select a, b from tbl order by a NULLS FIRST, b NULLS FIRST -- comment",
        )

    def test_order_by_multi_col_with_singleline_comment_and_limit(self):
        self.assert_hive_to_presto(
            "select a, b from tbl order by a, b -- comment\n limit 10",
            "select a, b from tbl order by a NULLS FIRST, b NULLS FIRST -- comment\n limit 10",
        )

    def test_order_by_col_with_multi_singleline_comment_and_limit(self):
        self.assert_hive_to_presto(
            "select a, b from tbl order by a, b -- comment1\n-- comment2 limit 10",
            "select a, b from tbl order by a NULLS FIRST, b NULLS FIRST -- comment1\n-- comment2 limit 10",
        )

    def test_order_by_multi_col_with_multiline_comment(self):
        self.assert_hive_to_presto(
            "select a, b from tbl order by a, b /*\n comment */",
            "select a, b from tbl order by a NULLS FIRST, b NULLS FIRST /*\n comment */",
        )

    def test_order_by_multi_col_with_multiline_comment_and_limit(self):
        self.assert_hive_to_presto(
            "select a, b from tbl order by a, b /* comment */ limit 10",
            "select a, b from tbl order by a NULLS FIRST, b NULLS FIRST /* comment */ limit 10",
        )

    def test_order_by_desc_asc_with_comment(self):
        self.assert_hive_to_presto(
            "select a, b from tbl order by a desc, b asc -- comment",
            "select a, b from tbl order by a desc, b asc NULLS FIRST -- comment",
        )

    def test_order_by_function_with_comment(self):
        self.assert_hive_to_presto(
            "select f(a, b) from t order by f(a, b) -- comment",
            "select f(a, b) from t order by f(a, b) NULLS FIRST -- comment",
        )

    def test_comment_text_that_looks_like_sql(self):
        self.assert_hive_to_presto(
            "select a from t -- comment2 limit 10",
            "select a from t -- comment2 limit 10",
        )

    def test_string_literal_with_line_comment_marker(self):
        self.assert_hive_to_presto(
            "select 'a--b' as s from t -- real",
            "select 'a--b' as s from t -- real",
        )

    def test_string_literal_with_block_comment_marker(self):
        self.assert_hive_to_presto(
            "select '/* not comment */' as s from t",
            "select '/* not comment */' as s from t",
        )

    def test_inline_block_comment_between_predicates(self):
        self.assert_hive_to_presto(
            "select a from t where a = 'x' /* mid */ and b = 1",
            "select a from t where a = 'x' /* mid */ and b = 1",
        )

    def test_leading_block_comment(self):
        self.assert_hive_to_presto(
            "/* lead */ select a from t",
            "/* lead */ select a from t",
        )

    def test_trailing_block_comment(self):
        self.assert_hive_to_presto(
            "select a from t /* tail */",
            "select a from t /* tail */",
        )

    def test_consecutive_line_comments(self):
        self.assert_hive_to_presto(
            "select a from t -- c1\n-- c2\n",
            "select a from t -- c1\n-- c2\n",
        )

    def test_crlf_line_comment(self):
        self.assert_hive_to_presto(
            "select a from t\r\n-- comment\r\nwhere a = 1",
            "select a from t\r\n-- comment\r\nwhere a = 1",
        )

    def test_tab_and_line_comment(self):
        self.assert_hive_to_presto(
            "select a\tfrom t\t-- tab comment\n",
            "select a\tfrom t\t-- tab comment\n",
        )

    def test_unicode_comment(self):
        self.assert_hive_to_presto(
            "select a from t -- 中文注释",
            "select a from t -- 中文注释",
        )

    def test_multiple_array_indexes(self):
        self.assert_hive_to_presto(
            "select arr[0], arr[1] from t -- comment",
            "select arr[1], arr[2] from t -- comment",
        )

    def test_quoted_identifier_hive_to_presto(self):
        self.assert_hive_to_presto(
            "select `a`, b from t where b > 0 -- trailing",
            'select "a", b from t where b > 0 -- trailing',
        )

    def test_quoted_identifier_presto_to_hive(self):
        self.assert_transpile(
            'select "a" from t -- comment',
            "presto",
            "hive",
            "select `a` from t -- comment",
        )

    def test_quoted_identifier_tsql_to_postgres(self):
        self.assert_transpile(
            "select [a], b from t",
            "tsql",
            "postgres",
            'select "a", b from t',
        )

    def test_quoted_identifier_mysql_to_postgres(self):
        self.assert_transpile(
            "select `a` from t -- comment",
            "mysql",
            "postgres",
            'select "a" from t -- comment',
        )

    def test_quoted_identifier_bigquery_to_snowflake(self):
        self.assert_transpile(
            "select `a` from t",
            "bigquery",
            "snowflake",
            'select "a" from t',
        )

    def test_hive_to_trino_comment(self):
        self.assert_transpile(
            "select a, b from t order by a, b -- comment",
            "hive",
            "trino",
            "select a, b from t order by a NULLS FIRST, b NULLS FIRST -- comment",
        )


if __name__ == "__main__":
    unittest.main()
