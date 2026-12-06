import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from harness.llm import Model, ModelRegistry, OpenRouterClient, OpenRouterError, WeightClass


class OpenRouterTests(unittest.TestCase):
    def setUp(self):
        self.frontier = Model("flagship", "vendor/flagship", WeightClass.FRONTIER)
        self.lightweight = Model("small", "vendor/small", WeightClass.LIGHTWEIGHT)
        self.registry = ModelRegistry([self.frontier, self.lightweight])
        self.client = OpenRouterClient(self.registry)

    def response(self, model_id, finish_reason="stop"):
        return io.BytesIO(json.dumps({
            "model": model_id,
            "choices": [{"message": {"content": "{}"}, "finish_reason": finish_reason}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 3, "cost": 0.001},
        }).encode())

    def test_both_classes_send_the_selected_model_and_return_usage(self):
        for model in (self.frontier, self.lightweight):
            with self.subTest(model=model.name), patch.dict("os.environ", OPENROUTER_API_KEY="test"):
                self.assertEqual(self.registry.for_weight_class(model.weight_class), (model,))
                with patch("harness.llm.urlopen", return_value=self.response(model.model_id)) as send:
                    completion = self.client.complete(model.name, "Test prompt")
                request = send.call_args.args[0]
                self.assertEqual(json.loads(request.data), {
                    "model": model.model_id,
                    "messages": [{"role": "user", "content": "Test prompt"}],
                })
                self.assertEqual(completion.model_id, model.model_id)
                self.assertEqual(completion.text, "{}")
                self.assertEqual((completion.input_tokens, completion.output_tokens), (12, 3))
                self.assertEqual(completion.cost_usd, 0.001)

    def test_rejects_model_substitution_and_truncation(self):
        cases = [
            (self.response("vendor/other"), "different model"),
            (self.response(self.frontier.model_id, "length"), "did not finish"),
        ]
        for response, message in cases:
            with self.subTest(message=message), patch.dict("os.environ", OPENROUTER_API_KEY="test"):
                with patch("harness.llm.urlopen", return_value=response):
                    with self.assertRaisesRegex(OpenRouterError, message):
                        self.client.complete("flagship", "Test")

    def test_missing_key_and_http_error(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(OpenRouterError, "OPENROUTER_API_KEY"):
                self.client.complete("flagship", "Test")
        error = HTTPError("https://openrouter.ai", 429, "rate limited", {}, io.BytesIO())
        with patch.dict("os.environ", OPENROUTER_API_KEY="test"):
            with patch("harness.llm.urlopen", side_effect=error):
                with self.assertRaisesRegex(OpenRouterError, "HTTP 429"):
                    self.client.complete("flagship", "Test")
