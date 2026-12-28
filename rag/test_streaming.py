import json
import unittest

from streaming import collect


class StreamTests(unittest.TestCase):
    def test_partial_unicode_and_escapes(self):
        answer = dict(answer='A "quote" and café', supported=True, quotes=["A"])
        body = json.dumps(answer)
        events = []
        lines = [json.dumps(dict(message=dict(content=c), done=i == len(body)-1))
                 for i, c in enumerate(body)]
        self.assertEqual(collect(lines, events.append), answer)
        self.assertGreater(len(events), 3)
        self.assertEqual(events[-1]["text"], answer["answer"])

    def test_truncated(self):
        with self.assertRaises(IOError):
            collect([], lambda event: None)
