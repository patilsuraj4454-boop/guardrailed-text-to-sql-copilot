import unittest

from text_to_sql import Copilot, classify_intent


class IntentTests(unittest.TestCase):
    def test_classifies_intents(self):
        self.assertEqual(classify_intent("total revenue")["intent"], "total")
        self.assertEqual(
            classify_intent("how many orders placed")["intent"], "count"
        )
        self.assertEqual(
            classify_intent("monthly revenue trend")["intent"], "monthly"
        )
        result = classify_intent("average order amount")
        self.assertEqual(result["intent"], "average")
        self.assertGreater(result["confidence"], 0.5)
        self.assertAlmostEqual(
            sum(result["probabilities"].values()), 1.0, places=2
        )

    def test_ask_includes_intent(self):
        with Copilot() as copilot:
            result = copilot.ask("total sales by region")
        self.assertIn("intent", result)
        self.assertIn(result["intent"]["intent"],
                      {"breakdown", "total", "top"})

    def test_ml_fallback_answers_paraphrase(self):
        with Copilot() as copilot:
            result = copilot.ask("overall income figure")
        self.assertTrue(result["rows"])


if __name__ == "__main__":
    unittest.main()
