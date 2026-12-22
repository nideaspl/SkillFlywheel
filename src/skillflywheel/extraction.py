from __future__ import annotations

import re

from .adapters import LLMAdapter
from .contracts import SkillDraft, SkillVersion, TaskSuccessEvent, WorkflowSpec
from .storage import SQLiteRepository

_SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|token|password)\s*[:=]\s*[^\s,]+"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9._-]+"),
]


def redact(text: str) -> str:
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text


class ExtractionService:
    def __init__(self, repository: SQLiteRepository, adapter: LLMAdapter):
        self.repository = repository
        self.adapter = adapter

    def extract(self, event: TaskSuccessEvent) -> SkillVersion:
        if not event.successful:
            raise ValueError("only successful tasks can be extracted")
        prompt = (
            "Convert this successful task into a reusable workflow. "
            "Use only declarative operations and no code.\n"
            f"Description: {redact(event.description)}\n"
            f"Output: {redact(event.output)}\n"
            f"Evidence: {redact(event.evidence)}"
        )
        generated = self.adapter.generate_json(prompt, WorkflowSpec.model_json_schema())
        workflow = WorkflowSpec.model_validate(generated)
        return self.repository.save_version(
            SkillDraft(
                name=f"Extracted: {event.task_id}",
                description=event.description,
                tags=["automatic-extraction"],
                workflow=workflow,
                source="automatic-extraction",
            )
        )
