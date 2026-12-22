from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from openai import OpenAI

from .demo import CSV_WORKFLOW


def openai_tools(mcp_tools: list[Any]) -> list[dict[str, Any]]:
    """Convert MCP tool declarations to Chat Completions function tools."""
    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.inputSchema,
            },
        }
        for tool in mcp_tools
    ]


def tool_result_text(result: Any) -> str:
    if result.structuredContent is not None:
        return json.dumps(result.structuredContent, ensure_ascii=False)
    return "\n".join(item.text for item in result.content if getattr(item, "text", None))


def build_mcp_server_environment(db_path: Path, workdir: Path) -> dict[str, str]:
    environment = os.environ.copy()
    environment.pop("OPENAI_API_KEY", None)
    environment.pop("ANTHROPIC_API_KEY", None)
    environment["SKILLFLYWHEEL_DB_PATH"] = str(db_path)
    environment["SKILLFLYWHEEL_WORKDIR"] = str(workdir)
    return environment


async def run_demo(
    prompt: str,
    model: str,
    workdir: Path,
    db_path: Path,
    max_tool_rounds: int = 8,
) -> str:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set")

    workdir.mkdir(parents=True, exist_ok=True)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    source_csv = workdir / "input.csv"
    source_csv.write_text(
        "region,category,units,status\n"
        "North,A,10,complete\n"
        "South,A,7,complete\n"
        "North,B,4,pending\n"
        "South,B,5,complete\n"
    )
    output_csv = workdir / "summary.csv"

    server_env = build_mcp_server_environment(db_path, workdir)
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "skillflywheel.mcp_server"],
        cwd=Path(__file__).resolve().parents[2],
        env=server_env,
    )

    client = OpenAI(api_key=api_key)
    async with stdio_client(parameters) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            tools = await session.list_tools()
            declarations = openai_tools(tools.tools)

            seed = await session.call_tool(
                "save_skill",
                {
                    "name": "CSV regional summary",
                    "description": ("Filter complete rows and summarize units by region."),
                    "tags": ["csv", "summary"],
                    "source": "openai-mcp-demo",
                    "workflow": CSV_WORKFLOW,
                },
            )
            seed_text = tool_result_text(seed)

            messages: list[dict[str, Any]] = [
                {
                    "role": "system",
                    "content": (
                        "You are testing the local SkillFlywheel MCP server. "
                        "Use only the supplied MCP tools. "
                        "Do not invent skill IDs or file paths."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"{prompt}\n\n"
                        f"The demo skill was saved through MCP: {seed_text}\n"
                        f"Input CSV: {source_csv}\n"
                        f"Output CSV: {output_csv}\n"
                    ),
                },
            ]

            for _ in range(max_tool_rounds):
                response = client.chat.completions.create(
                    model=model,
                    messages=messages,
                    tools=declarations,
                    tool_choice="auto",
                )
                choice = response.choices[0]
                assistant_message = choice.message
                if not assistant_message.tool_calls:
                    return assistant_message.content or ""

                messages.append(
                    {
                        "role": "assistant",
                        "content": assistant_message.content,
                        "tool_calls": [
                            {
                                "id": call.id,
                                "type": "function",
                                "function": {
                                    "name": call.function.name,
                                    "arguments": call.function.arguments,
                                },
                            }
                            for call in assistant_message.tool_calls
                        ],
                    }
                )

                for call in assistant_message.tool_calls:
                    arguments = json.loads(call.function.arguments)
                    result = await session.call_tool(call.function.name, arguments)
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.id,
                            "content": tool_result_text(result),
                        }
                    )

            return "The model reached the MCP tool round limit."


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Use the ChatGPT API to exercise the local SkillFlywheel MCP server."
    )
    parser.add_argument(
        "--model",
        default=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        help="OpenAI chat model; defaults to OPENAI_MODEL or gpt-4o-mini.",
    )
    parser.add_argument(
        "--workdir",
        type=Path,
        default=Path("./data/openai-mcp-demo"),
        help="Local directory containing demo input/output files.",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=Path("./data/skillflywheel.db"),
        help="SQLite database used by the MCP server.",
    )
    parser.add_argument(
        "--prompt",
        default=(
            "Search for the CSV regional summary skill, retrieve it, execute it "
            "with the supplied input and output paths, and summarize the result."
        ),
        help="Task sent to the ChatGPT API.",
    )
    parser.add_argument(
        "--max-tool-rounds",
        type=int,
        default=8,
        help="Maximum model-to-MCP tool-call rounds.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    try:
        answer = asyncio.run(
            run_demo(
                prompt=args.prompt,
                model=args.model,
                workdir=args.workdir.resolve(),
                db_path=args.db.resolve(),
                max_tool_rounds=args.max_tool_rounds,
            )
        )
    except Exception as exc:
        raise SystemExit(f"OpenAI MCP demo failed: {exc}") from exc
    print(answer)


if __name__ == "__main__":
    main()
