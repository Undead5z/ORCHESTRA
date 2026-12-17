"""Charge provider attempts before transport and usage before parsing."""
from datetime import datetime, timezone
from app.core.llm import LLMRequestBudgetError
from app.schemas.events import MissionEventType as Event


class MissionMeter:
    correcting = False
    outstanding = False

    def __init__(self, runtime, ceiling):
        self.runtime = runtime
        self.metrics = runtime.metrics
        self.budget = runtime.definition.configuration.budget
        self.limit = min(ceiling, self.budget.max_generation_requests)

    def finish(self):
        if self.outstanding:
            self.metrics.usage_complete = False
            self.outstanding = False

    def start(self):
        self.finish()
        r = self.runtime
        if r.cancellation.requested:
            raise LLMRequestBudgetError("Cancelled")
        if r.started_at and (datetime.now(timezone.utc)-r.started_at).total_seconds() >= self.budget.timeout_seconds:
            r.fail("mission_timeout", "Mission deadline exceeded.")
            raise LLMRequestBudgetError("Deadline exceeded")
        if self.metrics.generation_requests >= self.limit or (self.metrics.usage.total_tokens or 0) >= self.budget.max_total_tokens:
            code = "request_budget_exhausted" if self.metrics.generation_requests >= self.limit else "token_budget_exhausted"
            r.fail(code, code, r.current_task_id)
            r.event(Event.BUDGET_EXHAUSTED, code, task_id=r.current_task_id)
            raise LLMRequestBudgetError(code)
        self.metrics.generation_requests += 1
        self.metrics.correction_attempts += int(self.correcting)
        self.correcting = False
        self.outstanding = True

    def record(self, response):
        self.outstanding = False
        usage = self.metrics.usage
        for field in ("prompt_tokens", "completion_tokens", "total_tokens"):
            value = getattr(response, field, None)
            if value is None:
                self.metrics.usage_complete = False
            else:
                setattr(usage, field, (getattr(usage, field) or 0) + value)
