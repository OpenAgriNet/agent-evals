import pytest
from pydantic_ai import models
from pydantic_ai.models.test import TestModel

from evals.adapters.pydantic_ai_judge.judge import JudgeSettings, PydanticAiGrader
from evals.framework.mark.grader import Grade

models.ALLOW_MODEL_REQUESTS = False


@pytest.mark.anyio
async def test_returns_the_model_grade() -> None:
    grader = PydanticAiGrader(JudgeSettings(model="openai:gpt-5.4-mini"))
    model = TestModel(
        custom_output_args={"score": 1, "reason": "names the Rajkot mandi"}
    )

    with grader.agent.override(model=model):
        grade = await grader("Here is a reply: 2100 per quintal in Rajkot Mandi")

    assert grade == Grade(score=1, reason="names the Rajkot mandi")
