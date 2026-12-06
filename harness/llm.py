"""Model selection and one-shot OpenRouter completions for ATL."""

import json
import os
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


from .budget import MonthlyBudget, nanodollars


class WeightClass(StrEnum):
    FRONTIER = "frontier"
    LIGHTWEIGHT = "lightweight"


@dataclass(frozen=True)
class Model:
    name: str
    model_id: str
    weight_class: WeightClass
    context_tokens: int
    prompt_usd_per_million: int
    completion_usd_per_million: int
    max_output_tokens: int

    def __post_init__(self):
        vendor, _, model = self.model_id.partition("/")
        if not vendor or not model or self.model_id == "openrouter/auto":
            raise ValueError("An explicit OpenRouter model ID is required")
        if not 0 < self.max_output_tokens <= self.context_tokens:
            raise ValueError("Output token limit must be positive and fit the context window")
        if min(self.prompt_usd_per_million, self.completion_usd_per_million) < 0:
            raise ValueError("Price ceilings must be nonnegative")
        object.__setattr__(self, "weight_class", WeightClass(self.weight_class))


class ModelRegistry:
    def __init__(self, models: Iterable[Model]):
        self._models: dict[str, Model] = {}
        for model in models:
            if model.name in self._models:
                raise ValueError(f"Duplicate model name: {model.name}")
            self._models[model.name] = model

    def get(self, name: str) -> Model:
        return self._models[name]

    def for_weight_class(self, weight_class: WeightClass) -> tuple[Model, ...]:
        return tuple(model for model in self._models.values() if model.weight_class == weight_class)


@dataclass(frozen=True)
class Completion:
    text: str
    model_id: str
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal


class OpenRouterError(RuntimeError):
    pass


class OpenRouterClient:
    def __init__(self, registry: ModelRegistry, *, budget_path: Path = Path(".atl-budget.sqlite3"), timeout: float = 120):
        self.registry = registry
        self.timeout = timeout
        self.budget = MonthlyBudget(budget_path)

    def complete(self, model_name: str, prompt: str) -> Completion:
        model = self.registry.get(model_name)
        api_key = os.environ.get("OPENROUTER_API_KEY")
        if not api_key:
            raise OpenRouterError("Set OPENROUTER_API_KEY to call OpenRouter")

        payload = {
            "model": model.model_id,
            "max_tokens": model.max_output_tokens,
            "provider": {
                "allow_fallbacks": False,
                "require_parameters": True,
                "max_price": {
                    "prompt": model.prompt_usd_per_million,
                    "completion": model.completion_usd_per_million,
                    "request": 0,
                },
            },
            "messages": [{"role": "user", "content": prompt}],
        }
        request = Request(
            "https://openrouter.ai/api/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        # Reserve the full context at the permitted input price plus bounded output.
        maximum_cost = Decimal(
            model.context_tokens * model.prompt_usd_per_million
            + model.max_output_tokens * model.completion_usd_per_million
        ) / 1_000_000
        call_id = self.budget.reserve(model.model_id, nanodollars(maximum_cost))
        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.load(response, parse_float=Decimal)
        except HTTPError as error:
            error.close()
            raise OpenRouterError(f"OpenRouter returned HTTP {error.code}") from None
        except (URLError, TimeoutError):
            raise OpenRouterError("Could not complete the OpenRouter request") from None
        except ValueError:
            raise OpenRouterError("OpenRouter returned invalid JSON") from None

        try:
            usage = result.get("usage")
            reported_cost = usage.get("cost") if isinstance(usage, dict) else None
            if type(reported_cost) in (int, Decimal):
                cost = Decimal(reported_cost)
                if cost.is_finite() and cost >= 0:
                    self.budget.settle(call_id, cost)
                    if cost > maximum_cost:
                        raise OpenRouterError("OpenRouter exceeded the reserved request cost")
                else:
                    raise OpenRouterError("OpenRouter returned an invalid cost")
            else:
                raise OpenRouterError("OpenRouter did not report a cost; budget reservation retained")
            if result.get("error"):
                raise OpenRouterError("OpenRouter returned a completion error")
            if result["model"] != model.model_id:
                raise OpenRouterError("OpenRouter returned a different model than requested")
            choice = result["choices"][0]
            if choice["finish_reason"] != "stop":
                raise OpenRouterError("OpenRouter did not finish the completion normally")
            content = choice["message"]["content"]
            input_tokens = usage["prompt_tokens"]
            output_tokens = usage["completion_tokens"]
            if not isinstance(content, str) or not content.strip():
                raise OpenRouterError("OpenRouter returned an empty completion")
            if any(type(tokens) is not int or tokens < 0 for tokens in (input_tokens, output_tokens)):
                raise OpenRouterError("OpenRouter returned invalid token usage")
            return Completion(content, model.model_id, input_tokens, output_tokens, cost)
        except (AttributeError, KeyError, IndexError, TypeError):
            raise OpenRouterError("OpenRouter returned an unexpected completion format") from None
