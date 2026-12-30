import unittest

from text_to_sql import Copilot, UnsafeQuery, UnsupportedQuestion, ask, plan, run_sql, validate_sql
from text_to_sql.chart import ascii_bars, share, summary
from text_to_sql.database import create_empty_db, distinct_values, load_csv
from text_to_sql.guardrail import is_safe


class TestGuardrail(unittest.TestCase):
    def test_blocks_writes_and_ddl(self):
        for sql in [
            "DELETE FROM sales",
            "DROP TABLE sales",
            "UPDATE sales SET amount = 0",
            "INSERT INTO sales VALUES (1)",
            "ALTER TABLE sales ADD COLUMN x TEXT",
            "PRAGMA table_info(sales)",
            "ATTACH DATABASE 'x.db' AS x",
            "CREATE TABLE t (a INT)",
        ]:
            with self.assertRaises(UnsafeQuery, msg=sql):
                validate_sql(sql)

    def test_blocks_chaining_comments_and_into(self):
        for sql in [
            "SELECT 1; DROP TABLE sales",
            "SELECT * FROM sales -- comment",
            "SELECT * INTO backup FROM sales",
            "",
            "   ",
        ]:
            with self.assertRaises(UnsafeQuery, msg=sql):
                validate_sql(sql)

    def test_keyword_inside_string_literal_is_allowed(self):
        rows = run_sql("SELECT 'delete me' AS label")
        self.assertEqual(rows[0][0], "delete me")

    def test_is_safe(self):
        self.assertTrue(is_safe("SELECT COUNT(*) FROM sales"))
        self.assertFalse(is_safe("DELETE FROM sales"))


class TestPlanner(unittest.TestCase):
    def test_breakdowns(self):
        self.assertIn("GROUP BY region", plan("total sales by region").sql)
        self.assertIn("GROUP BY product", plan("sales by product").sql)
        self.assertIn("substr(order_date, 1, 7)", plan("monthly sales").sql)

    def test_filters_are_parameters(self):
        planned = plan("laptop sales in the west")
        self.assertIn("?", planned.sql)
        self.assertEqual(planned.params, ["West", "Laptop"])
        self.assertNotIn("West", planned.sql)

    def test_named_month_filter(self):
        planned = plan("total sales in march 2026")
        self.assertEqual(planned.params, ["2026-03"])

    def test_top_n_limit_is_parameter(self):
        planned = plan("top 2 products")
        self.assertEqual(planned.params, [2])

    def test_unsupported_question(self):
        with self.assertRaises(UnsupportedQuestion):
            plan("who is the best salesperson")


class TestCopilot(unittest.TestCase):
    def test_total_and_chart(self):
        result = ask("what is total sales")
        self.assertEqual(result["rows"][0][1], 690000)
        self.assertEqual(result["chart"]["type"], "bar")

    def test_by_region_order_and_share(self):
        result = ask("total sales by region")
        self.assertEqual(result["chart"]["labels"][0], "East")
        self.assertAlmostEqual(
            sum(row["share_pct"] for row in result["share"]), 100.0, places=0
        )

    def test_filtered_total(self):
        # West laptop rows: 120000 only.
        result = ask("laptop sales in the west")
        self.assertEqual(result["rows"][0][1], 120000)

    def test_top_products(self):
        result = ask("top 2 products")
        self.assertEqual(len(result["rows"]), 2)
        self.assertEqual(result["rows"][0][0], "Laptop")

    def test_order_count_and_average(self):
        self.assertEqual(ask("how many orders")["rows"][0][1], 8)
        self.assertEqual(ask("average order amount")["rows"][0][1], 86250)

    def test_hand_written_sql_is_guarded(self):
        with Copilot() as copilot:
            self.assertEqual(
                copilot.run_sql("SELECT COUNT(*) FROM sales")[0][0], 8
            )
            with self.assertRaises(UnsafeQuery):
                copilot.run_sql("DELETE FROM sales")


class TestDatabaseAndChart(unittest.TestCase):
    def test_load_csv(self):
        connection = create_empty_db()
        inserted = load_csv(
            connection,
            "order_date,region,product,quantity,amount\n"
            "2026-05-01,West,Phone,1,15000\n",
        )
        self.assertEqual(inserted, 1)
        self.assertEqual(distinct_values(connection, "region"), ["West"])

    def test_load_csv_rejects_bad_header(self):
        with self.assertRaises(ValueError):
            load_csv(create_empty_db(), "a,b,c\n1,2,3\n")

    def test_summary_and_ascii(self):
        rows = [("West", 100), ("East", 50)]
        self.assertEqual(summary(rows)["total"], 150)
        self.assertIn("West", ascii_bars(rows))
        self.assertEqual(share(rows)[0]["share_pct"], 66.7)


if __name__ == "__main__":
    unittest.main()
