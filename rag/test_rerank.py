import io
import json
import unittest
from unittest.mock import patch

from test_ranking import ranked


@patch("rerank.URL", "http://localhost:9000/rerank")
@patch("rerank.urlopen")
class RerankingTests(unittest.TestCase):
    def test_order_and_identifier_priority(self, send):
        send.side_effect = lambda *args, **kwargs: io.BytesIO(json.dumps(dict(results=[
            dict(index=1, relevance_score=.9), dict(index=0, relevance_score=.1)
        ])).encode())
        rows = (("INC-12 delayed", .9), ("INC-13 ready", .6))
        self.assertEqual(ranked("status", *rows)[0]["score"], .6)
        self.assertEqual(ranked("INC-12", *rows)[0]["score"], .9)

    def test_invalid_or_offline_preserves_order(self, send):
        send.side_effect = [io.BytesIO(b'{"results":[]}'), TimeoutError()]
        with self.assertLogs(level="WARNING"):
            for _ in range(2):
                self.assertEqual(ranked("status", ("first", .9), ("second", .6))[0]["score"], .9)
