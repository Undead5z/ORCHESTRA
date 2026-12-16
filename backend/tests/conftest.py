from types import SimpleNamespace

from app.core.llm import LLMResponse, StructuredLLMResponse


class FakeStructuredLLM:
    def __init__(self, payload: dict, *, model: str = "test/model", corrections: int = 0) -> None:
        self.payload = payload
        self.model = model
        self.corrections = corrections
        self.calls: list[dict] = []

    def complete_structured(self, **kwargs):
        self.calls.append(kwargs)
        value = kwargs["response_model"].model_validate(self.payload)
        response = LLMResponse(
            content=value.model_dump_json(), model=self.model, prompt_tokens=10,
            completion_tokens=20, total_tokens=30, duration_seconds=0.01,
        )
        return StructuredLLMResponse(
            value=value, response=response, correction_attempts=self.corrections,
            prompt_tokens=10, completion_tokens=20, total_tokens=30, duration_seconds=0.01,
        )
