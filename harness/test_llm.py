import io
import json
import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

from harness.budget import BudgetExceeded, MonthlyBudget, nanodollars
from harness.llm import Model, ModelRegistry, OpenRouterClient, OpenRouterError, WeightClass


class OpenRouterTests(unittest.TestCase):
    def setUp(self):
        self.frontier = Model("flagship", "vendor/flagship", WeightClass.FRONTIER, 100_000, 1, 2, 1000)
        self.lightweight = Model("small", "vendor/small", WeightClass.LIGHTWEIGHT, 100_000, 1, 2, 1000)
        self.registry = ModelRegistry([self.frontier, self.lightweight])
        directory = self.enterContext(TemporaryDirectory())
        self.budget_path = Path(directory) / "budget.sqlite3"
        self.client = OpenRouterClient(self.registry, budget_path=self.budget_path)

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
                    "max_tokens": 1000,
                    "provider": {
                        "allow_fallbacks": False,
                        "require_parameters": True,
                        "max_price": {"prompt": 1, "completion": 2, "request": 0},
                    },
                    "messages": [{"role": "user", "content": "Test prompt"}],
                })
                self.assertEqual(completion.model_id, model.model_id)
                self.assertEqual(completion.text, "{}")
                self.assertEqual((completion.input_tokens, completion.output_tokens), (12, 3))
                self.assertEqual(completion.cost_usd, Decimal("0.001"))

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

    def test_budget_blocks_before_sending_and_survives_restart(self):
        ledger = MonthlyBudget(self.budget_path)
        call = ledger.reserve("vendor/previous", nanodollars(Decimal("9.95")))
        ledger.settle(call, Decimal("9.95"))
        with patch.dict("os.environ", OPENROUTER_API_KEY="test"):
            with patch("harness.llm.urlopen") as send:
                with self.assertRaises(BudgetExceeded):
                    self.client.complete("flagship", "Test")
                send.assert_not_called()
        self.assertEqual(ledger.totals(), (Decimal("9.95"), Decimal(0)))

    def test_unknown_cost_retains_reservation(self):
        with patch.dict("os.environ", OPENROUTER_API_KEY="test"):
            with patch("harness.llm.urlopen", side_effect=TimeoutError):
                with self.assertRaises(OpenRouterError):
                    self.client.complete("flagship", "Test")
        self.assertEqual(self.client.budget.totals(), (Decimal(0), Decimal("0.102")))

    def test_truncated_response_still_counts_cost(self):
        with patch.dict("os.environ", OPENROUTER_API_KEY="test"):
            response = self.response(self.frontier.model_id, "length")
            with patch("harness.llm.urlopen", return_value=response):
                with self.assertRaises(OpenRouterError):
                    self.client.complete("flagship", "Test")
        self.assertEqual(self.client.budget.totals(), (Decimal("0.001"), Decimal(0)))
