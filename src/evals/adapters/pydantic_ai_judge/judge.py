from pydantic import BaseModel, ConfigDict
from pydantic_ai import Agent

from evals.framework.mark.grader import Grade


class JudgeSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    model: str
    temperature: float = 0
    max_tokens: int = 500


class PydanticAiGrader:
    def __init__(self, settings: JudgeSettings) -> None:
        self.agent = Agent(
            name="Judge",
            model=settings.model,
            output_type=Grade,
            model_settings={
                "temperature": settings.temperature,
                "max_tokens": settings.max_tokens,
            },
            defer_model_check=True,
        )

    async def __call__(self, prompt: str) -> Grade:
        result = await self.agent.run(user_prompt=prompt)
        return result.output
