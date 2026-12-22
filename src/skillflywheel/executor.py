from __future__ import annotations

import hashlib
import json
import os
import signal
import tempfile
import time
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

import pandas as pd

from .contracts import (
    ErrorEnvelope,
    ExecutionResult,
    SkillCallArgs,
    VerificationCase,
    VerificationCaseResult,
    VerificationReport,
    WorkflowSpec,
)


class SafetyError(ValueError):
    pass


@dataclass
class _CompositionState:
    max_depth: int
    max_calls: int
    depth: int = 0
    calls: int = 0


def _safe_path(workdir: Path, raw: str) -> Path:
    root = workdir.resolve()
    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise SafetyError(f"path is outside workdir: {raw}") from exc
    return resolved


def _csv_read(path: str, workdir: Path, limits: Any) -> pd.DataFrame:
    resolved = _safe_path(workdir, path)
    if not resolved.is_file():
        raise FileNotFoundError(f"input file not found: {path}")
    if resolved.stat().st_size > limits.max_input_bytes:
        raise SafetyError("input exceeds byte limit")
    frame = pd.read_csv(resolved)
    if len(frame) > limits.max_rows:
        raise SafetyError("input exceeds row limit")
    if len(frame.columns) > limits.max_columns:
        raise SafetyError("input exceeds column limit")
    return frame


def _csv_write(data: pd.DataFrame, path: str, workdir: Path, limits: Any) -> str:
    if len(data) > limits.max_rows:
        raise SafetyError("output exceeds row limit")
    if len(data.columns) > limits.max_columns:
        raise SafetyError("output exceeds column limit")
    resolved = _safe_path(workdir, path)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", dir=resolved.parent, prefix=".skillflywheel-", delete=False
        ) as handle:
            temporary = Path(handle.name)
            data.to_csv(handle, index=False)
        if temporary.stat().st_size > limits.max_output_bytes:
            raise SafetyError("output exceeds byte limit")
        os.replace(temporary, resolved)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
    return str(resolved)


def _select(data: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    missing = set(columns) - set(data.columns)
    if missing:
        raise ValueError(f"unknown columns: {sorted(missing)}")
    return data.loc[:, columns]


def _filter(data: pd.DataFrame, column: str, operator: str, value: Any) -> pd.DataFrame:
    if column not in data.columns:
        raise ValueError(f"unknown column: {column}")
    operators = {
        "eq": lambda series: series == value,
        "ne": lambda series: series != value,
        "gt": lambda series: series > value,
        "gte": lambda series: series >= value,
        "lt": lambda series: series < value,
        "lte": lambda series: series <= value,
        "in": lambda series: series.isin(value),
    }
    if operator not in operators:
        raise ValueError(f"unsupported filter operator: {operator}")
    return data.loc[operators[operator](data[column])]


def _rename(data: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    if not set(mapping).issubset(data.columns):
        raise ValueError("rename mapping contains unknown columns")
    return data.rename(columns=mapping)


def _drop_nulls(data: pd.DataFrame, columns: list[str] | None = None) -> pd.DataFrame:
    return data.dropna(subset=columns)


def _group_by(data: pd.DataFrame, by: list[str], aggregations: dict[str, str]) -> pd.DataFrame:
    allowed = {"sum", "mean", "count", "min", "max"}
    if any(operation not in allowed for operation in aggregations.values()):
        raise ValueError("unsupported aggregation")
    missing = (set(by) | set(aggregations)) - set(data.columns)
    if missing:
        raise ValueError(f"unknown columns: {sorted(missing)}")
    return data.groupby(by, as_index=False).agg(aggregations)


def _sort(data: pd.DataFrame, by: list[str], ascending: bool | list[bool] = True) -> pd.DataFrame:
    return data.sort_values(by=by, ascending=ascending)


def _add_constant(data: pd.DataFrame, column: str, value: Any) -> pd.DataFrame:
    result = data.copy()
    result[column] = value
    return result


def _multiply_columns(data: pd.DataFrame, left: str, right: str, output: str) -> pd.DataFrame:
    if left not in data.columns or right not in data.columns:
        raise ValueError("multiply columns contain unknown columns")
    result = data.copy()
    result[output] = result[left] * result[right]
    return result


class OperationRegistry:
    def __init__(self, workdir: Path):
        self.workdir = workdir.resolve()
        self._operations: dict[str, Callable[..., Any]] = {
            "csv.read": lambda path, limits: _csv_read(path, self.workdir, limits),
            "csv.write": lambda data, path, limits: _csv_write(data, path, self.workdir, limits),
            "dataframe.select": _select,
            "dataframe.filter": _filter,
            "dataframe.rename": _rename,
            "dataframe.drop_nulls": _drop_nulls,
            "dataframe.group_by": _group_by,
            "dataframe.sort": _sort,
            "dataframe.add_constant": _add_constant,
            "dataframe.multiply_columns": _multiply_columns,
        }

    def validate(self, workflow: WorkflowSpec) -> None:
        allowed = set(self._operations) | {"skill.call"}
        unknown = [step.op for step in workflow.steps if step.op not in allowed]
        if unknown:
            raise ValueError(f"unknown operations: {unknown}")

    def execute(self, name: str, args: dict[str, Any], limits: Any) -> Any:
        operation = self._operations.get(name)
        if operation is None:
            raise ValueError(f"unknown operation: {name}")
        if name in {"csv.read", "csv.write"}:
            args = {**args, "limits": limits}
        return operation(**args)


@contextmanager
def _timeout(milliseconds: int):
    if not hasattr(signal, "SIGALRM"):
        yield
        return

    def handler(signum: int, frame: Any) -> None:
        raise TimeoutError("workflow execution timed out")

    previous = signal.signal(signal.SIGALRM, handler)
    signal.setitimer(signal.ITIMER_REAL, milliseconds / 1000)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def _resolve(value: Any, inputs: dict[str, Any], steps: dict[str, Any]) -> Any:
    if isinstance(value, dict) and set(value) == {"$ref"}:
        ref = value["$ref"]
        if ref.startswith("inputs."):
            return inputs[ref.removeprefix("inputs.")]
        if ref.startswith("steps."):
            _, step_id, *path = ref.split(".")
            current: Any = steps[step_id]
            for field in path:
                current = current[field]
            return current
        raise ValueError(f"invalid reference: {ref}")
    if isinstance(value, list):
        return [_resolve(item, inputs, steps) for item in value]
    if isinstance(value, dict):
        return {key: _resolve(item, inputs, steps) for key, item in value.items()}
    return value


def _digest(value: Any) -> str:
    if isinstance(value, Path):
        value = str(value)
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


class WorkflowExecutor:
    def __init__(self, workdir: Path, repository: Any | None = None):
        self.workdir = workdir.resolve()
        self.registry = OperationRegistry(workdir)
        self.repository = repository

    def validate_composition(
        self,
        workflow: WorkflowSpec,
        stack: tuple[tuple[UUID, int], ...] = (),
        depth: int = 0,
        total_calls: list[int] | None = None,
        limits: Any | None = None,
    ) -> None:
        if self.repository is None:
            if any(step.op == "skill.call" for step in workflow.steps):
                raise ValueError("skill composition requires a repository")
            return

        limits = limits or workflow.limits
        total_calls = total_calls if total_calls is not None else [0]
        for step in workflow.steps:
            if step.op != "skill.call":
                continue
            total_calls[0] += 1
            if total_calls[0] > limits.max_nested_calls:
                raise SafetyError("workflow exceeds nested call limit")
            args = SkillCallArgs.model_validate(step.args)
            key = (args.skill_id, args.version)
            if key in stack:
                raise SafetyError("skill composition contains a cycle")
            child = self.repository.get_version(args.skill_id, args.version)
            if child.status not in {"verified", "active"}:
                raise ValueError(f"child skill {args.skill_id} v{args.version} is not verified")
            if depth >= limits.max_nested_depth:
                raise SafetyError("workflow exceeds nested depth limit")
            self.validate_composition(
                child.workflow,
                (*stack, key),
                depth + 1,
                total_calls,
                limits,
            )

    def execute(
        self,
        skill_id: UUID,
        version: int,
        workflow: WorkflowSpec,
        inputs: dict[str, Any],
        dry_run: bool = False,
        _composition_state: _CompositionState | None = None,
    ) -> ExecutionResult:
        started = time.perf_counter()
        input_digest = _digest(inputs)
        state = _composition_state or _CompositionState(
            max_depth=workflow.limits.max_nested_depth,
            max_calls=workflow.limits.max_nested_calls,
        )
        try:
            self.registry.validate(workflow)
            for input_spec in workflow.inputs:
                if input_spec.required and input_spec.name not in inputs:
                    raise ValueError(f"missing required input: {input_spec.name}")
            if len(workflow.steps) > workflow.limits.max_steps:
                raise SafetyError("workflow exceeds step limit")
            if state.depth > state.max_depth:
                raise SafetyError("workflow exceeds nested depth limit")
            if state.calls > state.max_calls:
                raise SafetyError("workflow exceeds nested call limit")
            if dry_run:
                return ExecutionResult(
                    skill_id=skill_id,
                    version=version,
                    ok=True,
                    outputs={},
                    trace=[],
                    latency_ms=0,
                    input_digest=input_digest,
                    output_digest=_digest({}),
                )

            step_results: dict[str, Any] = {}
            trace: list[dict[str, Any]] = []
            with _timeout(workflow.limits.timeout_ms):
                for step in workflow.steps:
                    step_started = time.perf_counter()
                    if step.op == "skill.call":
                        if self.repository is None:
                            raise ValueError("skill composition requires a repository")
                        call_args = SkillCallArgs.model_validate(step.args)
                        child = self.repository.get_version(call_args.skill_id, call_args.version)
                        if child.status not in {"verified", "active"}:
                            raise ValueError(
                                f"child skill {child.skill_id} v{child.version} is not verified"
                            )
                        child_inputs = _resolve(call_args.inputs, inputs, step_results)
                        state.depth += 1
                        state.calls += 1
                        try:
                            result = self.execute(
                                child.skill_id,
                                child.version,
                                child.workflow,
                                child_inputs,
                                _composition_state=state,
                            )
                        finally:
                            state.depth -= 1
                        if not result.ok:
                            raise RuntimeError(
                                result.error.message if result.error else "child failed"
                            )
                        if self.repository is not None:
                            self.repository.record_execution(result)
                        step_results[step.id] = {"outputs": result.outputs}
                        trace.append(
                            {
                                "step": step.id,
                                "operation": "skill.call",
                                "child_skill_id": str(child.skill_id),
                                "child_version": child.version,
                                "latency_ms": result.latency_ms,
                                "child_trace": result.trace,
                            }
                        )
                        continue

                    args = _resolve(step.args, inputs, step_results)
                    result = self.registry.execute(step.op, args, workflow.limits)
                    if isinstance(result, pd.DataFrame):
                        step_results[step.id] = {"data": result}
                    elif step.op == "csv.write":
                        step_results[step.id] = {"output": result}
                    else:
                        step_results[step.id] = result
                    trace.append(
                        {
                            "step": step.id,
                            "operation": step.op,
                            "latency_ms": round((time.perf_counter() - step_started) * 1000),
                            "rows": len(result) if isinstance(result, pd.DataFrame) else None,
                        }
                    )

            outputs = {
                output.name: _resolve({"$ref": output.ref}, inputs, step_results)
                for output in workflow.outputs
            }
            return ExecutionResult(
                skill_id=skill_id,
                version=version,
                ok=True,
                outputs=outputs,
                trace=trace,
                latency_ms=round((time.perf_counter() - started) * 1000),
                input_digest=input_digest,
                output_digest=_digest(outputs),
            )
        except Exception as exc:
            code = "SAFETY_VIOLATION" if isinstance(exc, SafetyError) else "EXECUTION_FAILED"
            error = ErrorEnvelope(code=code, message=str(exc))
            return ExecutionResult(
                skill_id=skill_id,
                version=version,
                ok=False,
                trace=[],
                latency_ms=round((time.perf_counter() - started) * 1000),
                input_digest=input_digest,
                output_digest=_digest({}),
                error=error,
            )


class VerificationService:
    def __init__(self, executor: WorkflowExecutor):
        self.executor = executor

    def verify(
        self,
        skill_id: UUID,
        version: int,
        workflow: WorkflowSpec,
        cases: list[VerificationCase],
    ) -> VerificationReport:
        results: list[VerificationCaseResult] = []
        for case in cases:
            execution = self.executor.execute(skill_id, version, workflow, case.inputs)
            if not execution.ok:
                results.append(
                    VerificationCaseResult(
                        name=case.name,
                        passed=False,
                        expected_output_digest=case.expected_output_digest,
                        actual_output_digest=execution.output_digest,
                        error=execution.error,
                    )
                )
                continue
            expected = case.expected_output_digest
            passed = expected is None or execution.output_digest == expected
            if expected is None and case.expected_outputs:
                passed = execution.outputs == case.expected_outputs
            results.append(
                VerificationCaseResult(
                    name=case.name,
                    passed=passed,
                    expected_output_digest=expected,
                    actual_output_digest=execution.output_digest,
                )
            )
        return VerificationReport(
            skill_id=skill_id,
            version=version,
            passed=all(case.passed for case in results),
            cases=results,
        )
