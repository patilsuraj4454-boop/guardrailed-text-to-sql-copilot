"""Local multinomial Naive Bayes intent classifier (stdlib only).

Trained in-process on the small labelled set below; no downloads,
no external service.  It classifies a business question into one of
the planner's intents and reports a calibrated-ish confidence from
the softmax over class log-scores.  The rule planner stays the
authority for SQL generation -- this model only routes / explains.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

TRAINING: dict[str, list[str]] = {
    "total": [
        "total sales", "total revenue", "how much did we sell",
        "overall income", "sum of sales", "revenue total",
        "what is the total amount sold", "gross sales figure",
    ],
    "breakdown": [
        "sales by region", "revenue by product", "breakdown by region",
        "split sales by product", "each region revenue",
        "per product sales", "region wise sales", "product wise revenue",
    ],
    "top": [
        "top 3 products", "best region", "highest revenue product",
        "top selling product", "best performing region",
        "rank products by revenue", "leading region", "top 5 regions",
    ],
    "count": [
        "how many orders", "order count", "number of orders",
        "count orders by region", "how many sales happened",
        "total orders placed", "orders per region count",
    ],
    "average": [
        "average order amount", "avg quantity", "mean order value",
        "average sales per order", "typical order amount",
        "average quantity by product", "mean revenue",
    ],
    "monthly": [
        "monthly sales", "sales by month", "revenue per month",
        "month wise trend", "monthly revenue trend",
        "sales over time by month", "each month total",
    ],
    "quantity": [
        "total quantity", "how many units sold", "units sold",
        "quantity sold by product", "total units", "volume of items sold",
    ],
}

_TOKEN = re.compile(r"[a-z]+")


def _tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


class IntentClassifier:
    """Multinomial Naive Bayes with Laplace smoothing."""

    def __init__(self, training: dict[str, list[str]] | None = None):
        data = training or TRAINING
        self.classes = sorted(data)
        self.doc_counts = Counter()
        self.token_counts: dict[str, Counter] = defaultdict(Counter)
        self.class_token_totals = Counter()
        vocab: set[str] = set()
        for label, examples in data.items():
            for example in examples:
                self.doc_counts[label] += 1
                for token in _tokens(example):
                    self.token_counts[label][token] += 1
                    self.class_token_totals[label] += 1
                    vocab.add(token)
        self.vocab = vocab
        self.total_docs = sum(self.doc_counts.values())

    def predict(self, question: str) -> dict:
        tokens = [t for t in _tokens(question) if t in self.vocab]
        log_scores: dict[str, float] = {}
        vocab_size = max(len(self.vocab), 1)
        for label in self.classes:
            score = math.log(self.doc_counts[label] / self.total_docs)
            denominator = self.class_token_totals[label] + vocab_size
            for token in tokens:
                score += math.log(
                    (self.token_counts[label][token] + 1) / denominator
                )
            log_scores[label] = score
        peak = max(log_scores.values())
        weights = {k: math.exp(v - peak) for k, v in log_scores.items()}
        total = sum(weights.values()) or 1.0
        probabilities = {k: round(v / total, 4) for k, v in weights.items()}
        intent = max(probabilities, key=probabilities.get)
        return {
            "intent": intent,
            "confidence": probabilities[intent],
            "probabilities": dict(
                sorted(probabilities.items(), key=lambda kv: -kv[1])
            ),
            "matched_tokens": tokens,
            "model": "multinomial-naive-bayes",
        }


_MODEL = IntentClassifier()


def classify_intent(question: str) -> dict:
    return _MODEL.predict(question or "")
