from skillflywheel.openai_mcp_demo import (
    build_mcp_server_environment,
    openai_tools,
    tool_result_text,
)


class Tool:
    name = "search_skills"
    description = "Search saved skills."
    inputSchema = {"type": "object", "properties": {}}


class Result:
    structuredContent = {"ok": True, "data": {"skills": []}, "error": None}
    content = []


def test_openai_tool_conversion() -> None:
    tools = openai_tools([Tool()])
    assert tools == [
        {
            "type": "function",
            "function": {
                "name": "search_skills",
                "description": "Search saved skills.",
                "parameters": {"type": "object", "properties": {}},
            },
        }
    ]


def test_structured_tool_result_is_json() -> None:
    assert tool_result_text(Result()) == ('{"ok": true, "data": {"skills": []}, "error": null}')


def test_mcp_environment_does_not_receive_api_keys(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "openai-secret")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "anthropic-secret")
    environment = build_mcp_server_environment(tmp_path / "registry.db", tmp_path / "workdir")
    assert "OPENAI_API_KEY" not in environment
    assert "ANTHROPIC_API_KEY" not in environment
    assert environment["SKILLFLYWHEEL_DB_PATH"] == str(tmp_path / "registry.db")
    assert environment["SKILLFLYWHEEL_WORKDIR"] == str(tmp_path / "workdir")
