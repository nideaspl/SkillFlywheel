from uuid import uuid4

import pandas as pd
import pytest

from skillflywheel.contracts import (
    SkillDraft,
    VerificationCase,
    WorkflowSpec,
)
from skillflywheel.executor import VerificationService, WorkflowExecutor
from skillflywheel.storage import SQLiteRepository


def test_csv_filter_group_sort(tmp_path) -> None:
    source = tmp_path / "input.csv"
    source.write_text(
        "region,units,status\n"
        "North,10,complete\n"
        "South,7,complete\n"
        "North,4,pending\n"
        "South,5,complete\n"
    )
    output = tmp_path / "output.csv"
    workflow = WorkflowSpec.model_validate(
        {
            "inputs": [
                {"name": "csv_path", "type": "csv_path"},
                {"name": "output_path", "type": "output_path"},
            ],
            "steps": [
                {
                    "id": "read",
                    "op": "csv.read",
                    "args": {"path": {"$ref": "inputs.csv_path"}},
                },
                {
                    "id": "filter",
                    "op": "dataframe.filter",
                    "args": {
                        "data": {"$ref": "steps.read.data"},
                        "column": "status",
                        "operator": "eq",
                        "value": "complete",
                    },
                },
                {
                    "id": "select",
                    "op": "dataframe.select",
                    "args": {
                        "data": {"$ref": "steps.filter.data"},
                        "columns": ["region", "units"],
                    },
                },
                {
                    "id": "group",
                    "op": "dataframe.group_by",
                    "args": {
                        "data": {"$ref": "steps.select.data"},
                        "by": ["region"],
                        "aggregations": {"units": "sum"},
                    },
                },
                {
                    "id": "sort",
                    "op": "dataframe.sort",
                    "args": {
                        "data": {"$ref": "steps.group.data"},
                        "by": ["units"],
                        "ascending": False,
                    },
                },
                {
                    "id": "write",
                    "op": "csv.write",
                    "args": {
                        "data": {"$ref": "steps.sort.data"},
                        "path": {"$ref": "inputs.output_path"},
                    },
                },
            ],
            "outputs": [{"name": "report", "ref": "steps.write.output"}],
        }
    )
    result = WorkflowExecutor(tmp_path).execute(
        __import__("uuid").uuid4(),
        1,
        workflow,
        {"csv_path": str(source), "output_path": str(output)},
    )
    assert result.ok
    pd.testing.assert_frame_equal(
        pd.read_csv(output),
        pd.DataFrame({"region": ["South", "North"], "units": [12, 10]}),
    )


def test_unknown_operation_is_rejected(tmp_path) -> None:
    workflow = WorkflowSpec.model_validate(
        {"steps": [{"id": "bad", "op": "system.run", "args": {}}]}
    )
    result = WorkflowExecutor(tmp_path).execute(__import__("uuid").uuid4(), 1, workflow, {})
    assert not result.ok
    assert result.error.code == "EXECUTION_FAILED"


def test_skill_composition_calls_verified_children(tmp_path) -> None:
    source = tmp_path / "input.csv"
    source.write_text("region,units\nNorth,10\nSouth,12\n")
    intermediate = tmp_path / "intermediate.csv"
    final = tmp_path / "final.csv"

    child_one = WorkflowSpec.model_validate(
        {
            "inputs": [
                {"name": "csv_path", "type": "csv_path"},
                {"name": "output_path", "type": "output_path"},
            ],
            "steps": [
                {
                    "id": "read",
                    "op": "csv.read",
                    "args": {"path": {"$ref": "inputs.csv_path"}},
                },
                {
                    "id": "write",
                    "op": "csv.write",
                    "args": {
                        "data": {"$ref": "steps.read.data"},
                        "path": {"$ref": "inputs.output_path"},
                    },
                },
            ],
            "outputs": [{"name": "report", "ref": "steps.write.output"}],
        }
    )
    child_two = WorkflowSpec.model_validate(
        {
            "inputs": [
                {"name": "csv_path", "type": "csv_path"},
                {"name": "output_path", "type": "output_path"},
            ],
            "steps": [
                {
                    "id": "read",
                    "op": "csv.read",
                    "args": {"path": {"$ref": "inputs.csv_path"}},
                },
                {
                    "id": "sort",
                    "op": "dataframe.sort",
                    "args": {
                        "data": {"$ref": "steps.read.data"},
                        "by": ["units"],
                        "ascending": False,
                    },
                },
                {
                    "id": "write",
                    "op": "csv.write",
                    "args": {
                        "data": {"$ref": "steps.sort.data"},
                        "path": {"$ref": "inputs.output_path"},
                    },
                },
            ],
            "outputs": [{"name": "report", "ref": "steps.write.output"}],
        }
    )
    parent = WorkflowSpec.model_validate(
        {
            "inputs": [
                {"name": "csv_path", "type": "csv_path"},
                {"name": "intermediate_path", "type": "output_path"},
                {"name": "output_path", "type": "output_path"},
            ],
            "steps": [
                {
                    "id": "copy",
                    "op": "skill.call",
                    "args": {
                        "skill_id": str(uuid4()),
                        "version": 1,
                        "inputs": {
                            "csv_path": {"$ref": "inputs.csv_path"},
                            "output_path": {"$ref": "inputs.intermediate_path"},
                        },
                    },
                },
                {
                    "id": "sort",
                    "op": "skill.call",
                    "args": {
                        "skill_id": str(uuid4()),
                        "version": 1,
                        "inputs": {
                            "csv_path": {"$ref": "steps.copy.outputs.report"},
                            "output_path": {"$ref": "inputs.output_path"},
                        },
                    },
                },
            ],
            "outputs": [{"name": "report", "ref": "steps.sort.outputs.report"}],
        }
    )

    repository = SQLiteRepository(tmp_path / "registry.db")
    executor = WorkflowExecutor(tmp_path, repository)
    first = repository.save_version(SkillDraft(name="Copy CSV", workflow=child_one))
    second = repository.save_version(SkillDraft(name="Sort CSV", workflow=child_two))

    parent_dict = parent.model_dump(mode="json")
    parent_dict["steps"][0]["args"]["skill_id"] = str(first.skill_id)
    parent_dict["steps"][1]["args"]["skill_id"] = str(second.skill_id)
    parent = WorkflowSpec.model_validate(parent_dict)

    with pytest.raises(ValueError, match="not verified"):
        executor.validate_composition(parent)

    verifier = VerificationService(executor)
    repository.record_verification(
        verifier.verify(
            first.skill_id,
            first.version,
            first.workflow,
            [
                VerificationCase(
                    name="copy",
                    inputs={
                        "csv_path": str(source),
                        "output_path": str(intermediate),
                    },
                    expected_outputs={"report": str(intermediate)},
                )
            ],
        )
    )
    repository.record_verification(
        verifier.verify(
            second.skill_id,
            second.version,
            second.workflow,
            [
                VerificationCase(
                    name="sort",
                    inputs={
                        "csv_path": str(intermediate),
                        "output_path": str(final),
                    },
                    expected_outputs={"report": str(final)},
                )
            ],
        )
    )

    executor.validate_composition(parent)
    result = executor.execute(
        __import__("uuid").uuid4(),
        1,
        parent,
        {
            "csv_path": str(source),
            "intermediate_path": str(intermediate),
            "output_path": str(final),
        },
    )
    assert result.ok
    assert result.outputs["report"] == str(final)
    pd.testing.assert_frame_equal(
        pd.read_csv(final),
        pd.DataFrame({"region": ["South", "North"], "units": [12, 10]}),
    )
