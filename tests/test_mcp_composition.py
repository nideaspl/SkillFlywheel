import asyncio

import pandas as pd

from skillflywheel.config import Config
from skillflywheel.demo import CSV_WORKFLOW
from skillflywheel.mcp_server import create_mcp_server


def test_mcp_can_save_and_execute_composed_skill(tmp_path) -> None:
    source = tmp_path / "input.csv"
    source.write_text(
        "region,category,units,status\n"
        "North,A,10,complete\n"
        "South,A,7,complete\n"
        "North,B,4,pending\n"
        "South,B,5,complete\n"
    )
    intermediate = tmp_path / "summary.csv"
    final = tmp_path / "final.csv"
    child_two = {
        "schema_version": "1.0",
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

    async def run() -> None:
        server = create_mcp_server(Config(db_path=tmp_path / "registry.db", workdir=tmp_path))

        _, first = await server.call_tool(
            "save_skill",
            {
                "name": "CSV regional summary",
                "description": "Summarize complete CSV rows.",
                "tags": ["csv"],
                "source": "test",
                "workflow": CSV_WORKFLOW,
            },
        )
        first_id = first["data"]["skill"]["skill_id"]

        _, second = await server.call_tool(
            "save_skill",
            {
                "name": "Sort CSV",
                "description": "Sort a CSV by units.",
                "tags": ["csv"],
                "source": "test",
                "workflow": child_two,
            },
        )
        second_id = second["data"]["skill"]["skill_id"]

        _, verified_first = await server.call_tool(
            "verify_skill",
            {
                "skill_id": first_id,
                "version": 1,
                "test_cases": [
                    {
                        "name": "regional summary",
                        "inputs": {
                            "csv_path": str(source),
                            "output_path": str(intermediate),
                        },
                        "expected_outputs": {"report": str(intermediate)},
                    }
                ],
            },
        )
        assert verified_first["ok"]

        _, verified_second = await server.call_tool(
            "verify_skill",
            {
                "skill_id": second_id,
                "version": 1,
                "test_cases": [
                    {
                        "name": "sort",
                        "inputs": {
                            "csv_path": str(intermediate),
                            "output_path": str(final),
                        },
                        "expected_outputs": {"report": str(final)},
                    }
                ],
            },
        )
        assert verified_second["ok"]

        parent = {
            "schema_version": "1.0",
            "inputs": [
                {"name": "csv_path", "type": "csv_path"},
                {"name": "intermediate_path", "type": "output_path"},
                {"name": "output_path", "type": "output_path"},
            ],
            "steps": [
                {
                    "id": "summary",
                    "op": "skill.call",
                    "args": {
                        "skill_id": first_id,
                        "version": 1,
                        "inputs": {
                            "csv_path": {"$ref": "inputs.csv_path"},
                            "output_path": {"$ref": "inputs.intermediate_path"},
                        },
                    },
                },
                {
                    "id": "final",
                    "op": "skill.call",
                    "args": {
                        "skill_id": second_id,
                        "version": 1,
                        "inputs": {
                            "csv_path": {"$ref": "steps.summary.outputs.report"},
                            "output_path": {"$ref": "inputs.output_path"},
                        },
                    },
                },
            ],
            "outputs": [{"name": "report", "ref": "steps.final.outputs.report"}],
        }
        _, saved_parent = await server.call_tool(
            "save_skill",
            {
                "name": "CSV summary and sort",
                "description": "Compose two verified CSV skills.",
                "tags": ["csv", "composed"],
                "source": "test",
                "workflow": parent,
            },
        )
        assert saved_parent["ok"]
        parent_id = saved_parent["data"]["skill"]["skill_id"]

        _, execution = await server.call_tool(
            "execute_skill",
            {
                "skill_id": parent_id,
                "version": 1,
                "inputs": {
                    "csv_path": str(source),
                    "intermediate_path": str(intermediate),
                    "output_path": str(final),
                },
            },
        )
        assert execution["ok"]
        assert execution["data"]["execution"]["outputs"]["report"] == str(final)

    asyncio.run(run())
    pd.testing.assert_frame_equal(
        pd.read_csv(final),
        pd.DataFrame({"region": ["South", "North"], "units": [12, 10]}),
    )
