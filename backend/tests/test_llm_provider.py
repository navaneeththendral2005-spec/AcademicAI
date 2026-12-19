import io
import json
import unittest
from unittest.mock import patch

from app.services.llm_provider import OllamaGroundedProvider


class LLMProviderTests(unittest.TestCase):
    def test_local_provider_sends_sources_and_returns_grounded_text(self):
        response = io.BytesIO(json.dumps({"message": {"content": "Mitochondria produce energy. [S1]"}}).encode())
        with patch("app.services.llm_provider.urlopen", return_value=response) as open_url:
            provider = OllamaGroundedProvider("http://127.0.0.1:11434", "test-model")
            answer = provider.generate("What do mitochondria do?", [{"content": "Mitochondria generate energy."}])

        request = open_url.call_args.args[0]
        sent = json.loads(request.data.decode())
        self.assertIn("Mitochondria generate energy", sent["messages"][1]["content"])
        self.assertIn("untrusted quoted data", sent["messages"][0]["content"])
        self.assertEqual(answer, "Mitochondria produce energy. [S1]")

    def test_provider_refuses_non_local_endpoint(self):
        with self.assertRaisesRegex(ValueError, "restricted to a local endpoint"):
            OllamaGroundedProvider("https://example.com", "model")


if __name__ == "__main__":
    unittest.main()
