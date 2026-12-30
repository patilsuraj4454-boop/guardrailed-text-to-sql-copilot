import unittest
from copilot import ask, run_sql, validate_sql, UnsafeQuery

class TestCopilot(unittest.TestCase):
    def test_by_region_chart(self):
        r = ask("total sales by region")
        self.assertIn("West", r["chart"]["labels"])
        self.assertEqual(len(r["chart"]["labels"]), len(r["chart"]["values"]))
    def test_total(self):
        self.assertEqual(ask("what is total sales")["rows"][0][1], 690000)
    def test_blocks_writes(self):
        for sql in ["DELETE FROM sales","DROP TABLE sales","UPDATE sales SET amount=0",
                    "SELECT 1; DROP TABLE sales","INSERT INTO sales VALUES(1)"]:
            with self.assertRaises(UnsafeQuery):
                validate_sql(sql)
    def test_allows_select(self):
        self.assertEqual(run_sql("SELECT COUNT(*) FROM sales")[0][0], 8)

if __name__ == "__main__":
    unittest.main()
