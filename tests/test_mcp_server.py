import asyncio

from skillflywheel.config import Config
from skillflywheel.mcp_server import create_mcp_server


def test_save_rejects_unknown_operation(tmp_path) -> None:
    server = create_mcp_server(Config(db_path=tmp_path / "registry.db", workdir=tmp_path))

    _, result = asyncio.run(
        server.call_tool(
            "save_skill",
            {
                "name": "Unknown operation",
                "description": "",
                "tags": [],
                "source": "test",
                "workflow": {
                    "schema_version": "1.0",
                    "steps": [{"id": "bad", "op": "system.run", "args": {}}],
                },
            },
        )
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "VALIDATION_ERROR"


def test_execution_failure_returns_error_envelope(tmp_path) -> None:
    server = create_mcp_server(Config(db_path=tmp_path / "registry.db", workdir=tmp_path))

    _, saved = asyncio.run(
        server.call_tool(
            "save_skill",
            {
                "name": "Missing input",
                "description": "",
                "tags": [],
                "source": "test",
                "workflow": {
                    "schema_version": "1.0",
                    "inputs": [{"name": "required", "type": "text", "required": True}],
                    "steps": [],
                    "outputs": [],
                },
            },
        )
    )
    skill_id = saved["data"]["skill"]["skill_id"]

    _, executed = asyncio.run(
        server.call_tool(
            "execute_skill",
            {"skill_id": skill_id, "version": 1, "inputs": {}},
        )
    )

    assert executed["ok"] is False
    assert executed["error"]["code"] == "EXECUTION_FAILED"
