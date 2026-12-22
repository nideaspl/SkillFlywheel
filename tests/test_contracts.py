import pytest
from pydantic import ValidationError

from skillflywheel.contracts import WorkflowSpec


def test_workflow_rejects_code_fields() -> None:
    with pytest.raises(ValidationError):
        WorkflowSpec.model_validate(
            {
                "steps": [
                    {
                        "id": "bad",
                        "op": "dataframe.select",
                        "args": {"code": "raise"},
                    }
                ]
            }
        )


def test_workflow_round_trip() -> None:
    workflow = WorkflowSpec(
        inputs=[],
        steps=[],
        outputs=[],
    )
    assert WorkflowSpec.model_validate_json(workflow.model_dump_json()) == workflow
