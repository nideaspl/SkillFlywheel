from __future__ import annotations

import json
import os
from typing import Any, Protocol

from .contracts import WorkflowSpec


class AdapterError(RuntimeError):
    pass


class LLMAdapter(Protocol):
    def generate_json(self, prompt: str, schema: dict[str, Any]) -> dict[str, Any]: ...


class FixtureAdapter:
    def __init__(self, workflow: dict[str, Any] | None = None):
        self.workflow = (
            workflow
            or WorkflowSpec(
                steps=[],
                outputs=[],
            ).model_dump()
        )

    def generate_json(self, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        return self.workflow


class OpenAIAdapter:
    def __init__(self, enabled: bool, model: str = "gpt-4o-mini"):
        self.enabled = enabled
        self.model = model

    def generate_json(self, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        if not self.enabled:
            raise AdapterError("external calls are disabled")
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise AdapterError("OPENAI_API_KEY is not set")
        try:
            from openai import OpenAI

            client = OpenAI(api_key=api_key)
            schema_text = json.dumps(schema, sort_keys=True)
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": (f"Return only JSON that matches this schema:\n{schema_text}"),
                    },
                    {"role": "user", "content": prompt},
                ],
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content
            if not content:
                raise AdapterError("OpenAI returned an empty response")
            return json.loads(content)
        except AdapterError:
            raise
        except Exception as exc:
            raise AdapterError(f"OpenAI adapter failed: {exc}") from exc


class AnthropicAdapter:
    def __init__(self, enabled: bool, model: str = "claude-3-5-haiku-latest"):
        self.enabled = enabled
        self.model = model

    def generate_json(self, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        if not self.enabled:
            raise AdapterError("external calls are disabled")
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise AdapterError("ANTHROPIC_API_KEY is not set")
        try:
            from anthropic import Anthropic

            client = Anthropic(api_key=api_key)
            schema_text = json.dumps(schema, sort_keys=True)
            response = client.messages.create(
                model=self.model,
                max_tokens=4096,
                system=(f"Return only JSON that matches this schema:\n{schema_text}"),
                messages=[{"role": "user", "content": prompt}],
            )
            content = response.content[0].text
            return json.loads(content)
        except AdapterError:
            raise
        except Exception as exc:
            raise AdapterError(f"Anthropic adapter failed: {exc}") from exc
