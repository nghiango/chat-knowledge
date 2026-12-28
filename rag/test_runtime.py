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
