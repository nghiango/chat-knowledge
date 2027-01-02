from io import BytesIO
import unittest
from unittest.mock import patch

import runtime


class DiagnosticTests(unittest.TestCase):
    @patch.object(runtime, "CHAT_MODEL", "chat:small")
    @patch("runtime.urlopen")
    def test_available_and_missing_models(self, fetch):
        fetch.return_value = BytesIO(b'{"models":[{"name":"embed:latest"},{"name":"chat:small"}]}')
        self.assertTrue(runtime.diagnostics("embed")["ready"])
        fetch.return_value = BytesIO(b'{"models":[{"name":"embed:latest"}]}')
        self.assertEqual(runtime.diagnostics("embed")["missing"], ["chat:small"])

    @patch("runtime.urlopen", side_effect=TimeoutError())
    def test_offline(self, fetch):
        self.assertFalse(runtime.diagnostics("embed")["ready"])

    @patch("runtime.urlopen")
    def test_only_installed_local_choices(self, fetch):
        fetch.return_value = BytesIO(b'{"models":[{"name":"qwen3:4b"},{"name":"remote:cloud"}]}')
        self.assertEqual(runtime.diagnostics("embed")["chatChoices"], ["qwen3:4b"])
        with self.assertRaises(ValueError), runtime.using_model("remote:cloud"):
            self.fail("arbitrary model accepted")

    def test_selection_is_request_scoped(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        barrier = Barrier(2)

        def read(model):
            with runtime.using_model(model):
                barrier.wait(timeout=3)
                return runtime.chat_options()
        with ThreadPoolExecutor(max_workers=2) as pool:
            options = list(pool.map(read, ["qwen3:4b", "qwen2.5:1.5b"]))
        self.assertEqual(options, [dict(model="qwen3:4b", think=False), dict(model="qwen2.5:1.5b")])
        with self.assertRaises(RuntimeError), runtime.using_model("qwen3:8b"):
            raise RuntimeError()
        self.assertEqual(runtime.chat_model(), runtime.CHAT_MODEL)

    def test_classic_and_agent_use_selected_model(self):
        import agent
        import answers
        import json
        from time import monotonic
        with runtime.using_model("qwen3:4b"):
            for module in [agent, answers]:
                with patch.object(module, "urlopen", return_value=BytesIO(b'{"message":{"content":"{}"}}')) as fetch:
                    if module is agent:
                        agent.decide("Plan", {}, {"query": agent.TEXT}, monotonic()+5)
                    else:
                        answers.generate("Topic", [])
                    body = json.loads(fetch.call_args.args[0].data)
                    self.assertEqual(body["model"], "qwen3:4b")
                    self.assertIs(body["think"], False)

    def test_explicit_abstention_does_not_enter_memory(self):
        import agent
        import answers
        import diagnostics
        text = "The evidence provided does not specify the library's closing time."
        source = dict(text="The library opens at 9 am.", score=.8, documentId="a")
        with patch("vectors.search", return_value=[source]), patch("agent.decide", side_effect=[
                dict(answer=text, citations=[1]), dict(supported=True, complete=True)]):
            result = diagnostics.run(agent, "When does the library close?", 1, [], None,
                                     enabled=True, search_budget=1)
            self.assertEqual(result["status"], "insufficient_evidence")
            self.assertFalse(result["sources"])
            self.assertNotIn("memory", result)
        self.assertIsNone(answers.verify(dict(answer=text, supported=True, quotes=[source["text"]]), [source]))
        self.assertFalse(answers.abstains("The JMM does not specify a clock speed."))
        self.assertFalse(answers.abstains("The available sources do not state a fee. Loans last 14 days."))
