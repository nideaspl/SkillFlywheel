from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator


def utc_now() -> datetime:
    return datetime.now(UTC)


class FrozenModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class WorkflowInput(FrozenModel):
    name: str = Field(min_length=1)
    type: Literal["csv_path", "output_path", "text", "number", "boolean"]
    required: bool = True


class WorkflowStep(FrozenModel):
    id: str = Field(min_length=1)
    op: str = Field(min_length=1)
    args: dict[str, Any] = Field(default_factory=dict)


class SkillCallArgs(FrozenModel):
    skill_id: UUID
    version: int = Field(ge=1)
    inputs: dict[str, Any] = Field(default_factory=dict)


class WorkflowOutput(FrozenModel):
    name: str = Field(min_length=1)
    ref: str = Field(min_length=1)


class ExecutionLimits(FrozenModel):
    max_steps: int = Field(default=32, ge=1, le=100)
    max_rows: int = Field(default=100_000, ge=1)
    max_input_bytes: int = Field(default=104_857_600, ge=1)
    max_output_bytes: int = Field(default=104_857_600, ge=1)
    max_columns: int = Field(default=256, ge=1)
    timeout_ms: int = Field(default=30_000, ge=1)
    max_nested_depth: int = Field(default=4, ge=1, le=10)
    max_nested_calls: int = Field(default=16, ge=1, le=100)


class WorkflowSpec(FrozenModel):
    schema_version: Literal["1.0"] = "1.0"
    inputs: list[WorkflowInput] = Field(default_factory=list)
    steps: list[WorkflowStep] = Field(default_factory=list)
    outputs: list[WorkflowOutput] = Field(default_factory=list)
    limits: ExecutionLimits = Field(default_factory=ExecutionLimits)

    @model_validator(mode="after")
    def validate_structure(self) -> WorkflowSpec:
        ids = [step.id for step in self.steps]
        if len(ids) != len(set(ids)):
            raise ValueError("workflow step IDs must be unique")
        if any(not step.op or "." not in step.op for step in self.steps):
            raise ValueError("operation names must use a namespace")
        forbidden = {
            "code",
            "callable",
            "python",
            "shell",
            "expression",
            "eval",
            "exec",
        }

        def inspect(value: Any) -> None:
            if isinstance(value, dict):
                for key, item in value.items():
                    if key.lower() in forbidden:
                        raise ValueError(f"forbidden workflow argument: {key}")
                    inspect(item)
            elif isinstance(value, list):
                for item in value:
                    inspect(item)

        for step in self.steps:
            inspect(step.args)
        return self


class SkillDraft(FrozenModel):
    name: str = Field(min_length=1)
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    workflow: WorkflowSpec
    source: str = "manual"


class SkillVersion(FrozenModel):
    id: UUID = Field(default_factory=uuid4)
    skill_id: UUID
    version: int = Field(ge=1)
    name: str
    description: str
    tags: list[str]
    workflow: WorkflowSpec
    checksum: str
    status: Literal["candidate", "verified", "active", "disabled"] = "candidate"
    source: str
    created_at: datetime = Field(default_factory=utc_now)


class ErrorEnvelope(FrozenModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class MCPEnvelope(FrozenModel):
    ok: bool
    data: dict[str, Any] | None = None
    error: ErrorEnvelope | None = None


class ExecutionResult(FrozenModel):
    id: UUID = Field(default_factory=uuid4)
    skill_id: UUID
    version: int
    ok: bool
    outputs: dict[str, Any] = Field(default_factory=dict)
    trace: list[dict[str, Any]] = Field(default_factory=list)
    latency_ms: int = Field(ge=0)
    input_digest: str
    output_digest: str
    error: ErrorEnvelope | None = None
    created_at: datetime = Field(default_factory=utc_now)


class VerificationCase(FrozenModel):
    name: str
    inputs: dict[str, Any]
    expected_outputs: dict[str, Any] = Field(default_factory=dict)
    expected_output_digest: str | None = None


class VerificationCaseResult(FrozenModel):
    name: str
    passed: bool
    expected_output_digest: str | None
    actual_output_digest: str
    error: ErrorEnvelope | None = None


class VerificationReport(FrozenModel):
    id: UUID = Field(default_factory=uuid4)
    skill_id: UUID
    version: int
    passed: bool
    cases: list[VerificationCaseResult]
    created_at: datetime = Field(default_factory=utc_now)


class TaskSuccessEvent(FrozenModel):
    task_id: str
    successful: bool
    description: str
    output: str
    evidence: str = ""
    verification_cases: list[VerificationCase] = Field(default_factory=list)


class ProviderUsage(FrozenModel):
    provider: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: int | None = None


class BenchmarkSample(FrozenModel):
    id: UUID = Field(default_factory=uuid4)
    run_id: UUID
    case_id: str
    baseline_tokens: int | None = None
    skill_tokens: int | None = None
    baseline_cost_usd: float | None = None
    skill_cost_usd: float | None = None
    baseline_latency_ms: int | None = None
    skill_latency_ms: int | None = None
    baseline_correct: bool | None = None
    skill_correct: bool | None = None
    source: str
    created_at: datetime = Field(default_factory=utc_now)
