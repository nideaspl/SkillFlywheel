from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pandas as pd

from .adapters import FixtureAdapter
from .config import Config
from .contracts import SkillDraft, TaskSuccessEvent, VerificationCase
from .executor import VerificationService, WorkflowExecutor
from .extraction import ExtractionService
from .storage import SQLiteRepository

CSV_WORKFLOW = {
    "schema_version": "1.0",
    "inputs": [
        {"name": "csv_path", "type": "csv_path", "required": True},
        {"name": "output_path", "type": "output_path", "required": True},
    ],
    "steps": [
        {
            "id": "read",
            "op": "csv.read",
            "args": {"path": {"$ref": "inputs.csv_path"}},
        },
        {
            "id": "completed",
            "op": "dataframe.filter",
            "args": {
                "data": {"$ref": "steps.read.data"},
                "column": "status",
                "operator": "eq",
                "value": "complete",
            },
        },
        {
            "id": "selected",
            "op": "dataframe.select",
            "args": {
                "data": {"$ref": "steps.completed.data"},
                "columns": ["region", "units"],
            },
        },
        {
            "id": "summed",
            "op": "dataframe.group_by",
            "args": {
                "data": {"$ref": "steps.selected.data"},
                "by": ["region"],
                "aggregations": {"units": "sum"},
            },
        },
        {
            "id": "sorted",
            "op": "dataframe.sort",
            "args": {
                "data": {"$ref": "steps.summed.data"},
                "by": ["units"],
                "ascending": False,
            },
        },
        {
            "id": "write",
            "op": "csv.write",
            "args": {
                "data": {"$ref": "steps.sorted.data"},
                "path": {"$ref": "inputs.output_path"},
            },
        },
    ],
    "outputs": [{"name": "report", "ref": "steps.write.output"}],
}


def run_demo() -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="skillflywheel-") as directory:
        workdir = Path(directory)
        config = Config(db_path=workdir / "skillflywheel.db", workdir=workdir)
        repository = SQLiteRepository(config.db_path)
        executor = WorkflowExecutor(config.workdir, repository)

        source = workdir / "input.csv"
        source.write_text(
            "region,category,units,status\n"
            "North,A,10,complete\n"
            "South,A,7,complete\n"
            "North,B,4,pending\n"
            "South,B,5,complete\n"
        )
        output = workdir / "summary.csv"
        draft = SkillDraft(
            name="CSV regional summary",
            description="Filter complete rows and summarize units by region.",
            tags=["csv", "summary"],
            workflow=CSV_WORKFLOW,
            source="demo",
        )
        skill = repository.save_version(draft)
        found = repository.search("CSV regional", ["csv"], 10)
        retrieved = repository.get_version(skill.skill_id)
        execution = executor.execute(
            skill.skill_id,
            skill.version,
            skill.workflow,
            {"csv_path": str(source), "output_path": str(output)},
        )
        if not execution.ok:
            raise RuntimeError(execution.error.message if execution.error else "failed")

        actual = pd.read_csv(output)
        expected = pd.DataFrame({"region": ["South", "North"], "units": [12, 10]})
        pd.testing.assert_frame_equal(actual, expected)

        verifier = VerificationService(executor)
        report = verifier.verify(
            skill.skill_id,
            skill.version,
            skill.workflow,
            [
                VerificationCase(
                    name="regional summary",
                    inputs={
                        "csv_path": str(source),
                        "output_path": str(output),
                    },
                    expected_outputs=execution.outputs,
                )
            ],
        )
        repository.record_verification(report)

        extraction = ExtractionService(repository, FixtureAdapter(CSV_WORKFLOW))
        extracted = extraction.extract(
            TaskSuccessEvent(
                task_id="demo-task",
                successful=True,
                description="Create a regional CSV summary.",
                output="A CSV summary grouped by region.",
                evidence="The task produced a verified regional summary.",
            )
        )
        return {
            "skill_id": str(skill.skill_id),
            "version": skill.version,
            "search_count": len(found),
            "retrieved": retrieved.name,
            "execution_ok": execution.ok,
            "verification_passed": report.passed,
            "extracted_version": extracted.version,
            "output": actual.to_dict(orient="records"),
        }


def main() -> None:
    print(json.dumps(run_demo(), indent=2))


if __name__ == "__main__":
    main()
