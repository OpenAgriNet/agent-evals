import pytest
from pydantic_ai import models
from pydantic_ai.models.test import TestModel

from evals.adapters.pydantic_ai_judge.judge import JudgeSettings, PydanticAiJudge
from evals.framework.mark.judge import Verdict

models.ALLOW_MODEL_REQUESTS = False


@pytest.mark.anyio
async def test_returns_the_model_verdict() -> None:
    judge = PydanticAiJudge(JudgeSettings(model="openai:gpt-5.4-mini"))
    model = TestModel(
        custom_output_args={"is_met": True, "reason": "names the Rajkot mandi"}
    )

    with judge.agent.override(model=model):
        verdict = await judge("Here is a reply: 2100 per quintal in Rajkot Mandi")

    assert verdict == Verdict(is_met=True, reason="names the Rajkot mandi")
