"""Generate, validate, and publish both plans for an approved match."""

import json
import os
from collections import Counter
from collections.abc import Callable
from importlib import import_module
from pathlib import Path
from tempfile import NamedTemporaryFile

from .failure import InvalidPlanNotice, reject_invalid_plan
from .llm import OpenRouterClient
from .prompt import Side, build_plan_prompt
from .scenario import Scenario
from .selection import ScenarioApproval


# The protocol lives in a hyphenated directory and also provides its own CLI.
_validator = import_module("engine.plan-protocol.atlplan.validate")
_strict_json = import_module("engine.plan-protocol.atlplan.jsonschema_lite").loads_strict


def validate_plan_context(scenario: Scenario, context: dict) -> None:
    context_errors = _validator.validate_scenario(context)
    if context_errors:
        raise ValueError("Invalid plan context: " + " | ".join(context_errors))
    expected = Counter()
    for army in (scenario.axis, scenario.allies):
        for group in army.units:
            expected[army.faction_id, group.unit_id] += group.count
    actual = Counter((unit["side"], unit["type"]) for unit in context["units"])
    if (context["scenario"] != scenario.scenario_id
            or set(context["sides"]) != {scenario.axis.faction_id, scenario.allies.faction_id}
            or context.get("time_limit_s", scenario.time_limit_s) != scenario.time_limit_s
            or actual != expected):
        raise ValueError("Plan context does not match the approved scenario and armies")


def generate_plans(
    client: OpenRouterClient,
    scenario: Scenario,
    *,
    approval: ScenarioApproval,
    context: dict,
    models: dict[Side, str],
    capabilities: str,
    output: Path,
    notify: Callable[[InvalidPlanNotice], None],
) -> None:
    """Publish a JSON object keyed by side after both plans pass P4 validation."""
    approval.verify(scenario)
    validate_plan_context(scenario, context)
    context = {**context, "time_limit_s": scenario.time_limit_s}
    if set(models) != {"axis", "allies"}:
        raise ValueError("Provide a model for axis and allies")
    for model in models.values():
        client.registry.get(model)

    schema = json.dumps(_validator.load_schema("plan.schema.json"), separators=(",", ":"))
    context_text = json.dumps(context, ensure_ascii=False, sort_keys=True)
    plans = {}
    for side, army in (("axis", scenario.axis), ("allies", scenario.allies)):
        rules = (
            f"Set the plan's side field to {json.dumps(army.faction_id)}. "
            "Use the unit IDs and named points from the validation context.\n"
            f"Plan JSON Schema\n{schema}\n\nValidation context\n{context_text}"
        )
        prompt = build_plan_prompt(scenario, side, rules=rules, capabilities=capabilities)
        completion = client.complete(models[side], prompt)
        try:
            if len(completion.text.encode("utf-8")) > _validator.MAX_PLAN_BYTES:
                raise ValueError("Plan exceeds the protocol size limit")
            plan = _strict_json(completion.text)
        except (ValueError, RecursionError):
            errors = ("Completion must contain one strict JSON plan within the protocol size limit",)
        else:
            report = _validator.validate_plan(plan, context)
            errors = tuple(str(issue) for issue in report.errors)
            if report.ok and plan["side"] != army.faction_id:
                errors = ("Plan side does not match the assigned faction",)
        if errors:
            reject_invalid_plan(
                InvalidPlanNotice(scenario.scenario_id, side, completion.model_id, errors), notify=notify
            )
        plans[side] = plan

    # Publish the pair in one replacement so a failed attempt cannot expose half a match.
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(plans, stream, indent=2, ensure_ascii=True, allow_nan=False)
            stream.write("\n")
            stream.close()
            os.replace(temporary, output)
        finally:
            temporary.unlink(missing_ok=True)
