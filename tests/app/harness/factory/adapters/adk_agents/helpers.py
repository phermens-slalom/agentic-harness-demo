from harness.factory.adapters.adk_agents import (
    PlanOut,
    TriageOut,
)
from harness.models import (
    Issue,
)
from pydantic import ValidationError

ISSUE = Issue(repo="example-org/quotes", number=1, title="Fix rounding", body="secret-issue-body", labels=[])


ENV = {"HARNESS_MODEL_DEFAULT": "model-a", "HARNESS_MODEL_REVIEWER": "model-b"}


def invalid(schema):
    try:
        schema.model_validate_json('{"leaked": "model-said-this"}')
    except ValidationError as e:
        return e
    raise AssertionError("expected a validation error")


class FakeLLM:
    """Scripted StructuredLLM: each item is a model instance to return or an exception to raise."""

    def __init__(self, *script):
        self.script = list(script)
        self.calls: list[tuple[str, str, str, str]] = []

    async def ask(self, role, model, instruction, prompt, schema):
        self.calls.append((role, model, instruction, prompt))
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


GOOD_TRIAGE = TriageOut(summary="s", estimated_size="s", files=["agent/a.py"])


GOOD_PLAN = PlanOut(
    steps=["x"], acceptance_criteria=["y"], files=["agent/a.py"], touches_sensitive_areas=True
)
