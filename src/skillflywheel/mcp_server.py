from __future__ import annotations

from typing import Any
from uuid import UUID

from mcp.server.fastmcp import FastMCP

from .config import Config
from .contracts import (
    ErrorEnvelope,
    SkillDraft,
    VerificationCase,
    WorkflowSpec,
)
from .executor import VerificationService, WorkflowExecutor
from .storage import SQLiteRepository


def _ok(data: dict[str, Any]) -> dict[str, Any]:
    return {"ok": True, "data": data, "error": None}


def _error(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "ok": False,
        "data": None,
        "error": ErrorEnvelope(
            code=code,
            message=message,
            details=details or {},
        ).model_dump(mode="json"),
    }


def create_mcp_server(config: Config | None = None) -> FastMCP:
    config = config or Config.from_env()
    repository = SQLiteRepository(config.db_path)
    executor = WorkflowExecutor(config.workdir, repository)
    verifier = VerificationService(executor)
    mcp = FastMCP("SkillFlywheel")

    @mcp.tool()
    def search_skills(query: str, tags: list[str] | None = None, limit: int = 10) -> dict[str, Any]:
        """Search saved skills."""
        try:
            return _ok({"skills": repository.search(query, tags or [], min(max(limit, 1), 100))})
        except Exception as exc:
            return _error("INTERNAL_ERROR", str(exc))

    @mcp.tool()
    def save_skill(
        name: str,
        description: str,
        tags: list[str],
        workflow: dict[str, Any],
        source: str = "manual",
        skill_id: str | None = None,
    ) -> dict[str, Any]:
        """Save a new skill or immutable skill version."""
        try:
            parsed = WorkflowSpec.model_validate(workflow)
            executor.registry.validate(parsed)
            executor.validate_composition(parsed)
            draft = SkillDraft(
                name=name,
                description=description,
                tags=tags,
                workflow=parsed,
                source=source,
            )
            version = repository.save_version(draft, UUID(skill_id) if skill_id else None)
            return _ok({"skill": version.model_dump(mode="json")})
        except (KeyError, ValueError) as exc:
            return _error("VALIDATION_ERROR", str(exc))
        except Exception as exc:
            return _error("INTERNAL_ERROR", str(exc))

    @mcp.tool()
    def get_skill(skill_id: str, version: int | None = None) -> dict[str, Any]:
        """Retrieve an active/latest verified skill version."""
        try:
            skill = repository.get_version(UUID(skill_id), version)
            return _ok({"skill": skill.model_dump(mode="json")})
        except KeyError as exc:
            return _error("NOT_FOUND", str(exc))
        except Exception as exc:
            return _error("INTERNAL_ERROR", str(exc))

    @mcp.tool()
    def execute_skill(
        skill_id: str,
        inputs: dict[str, Any],
        version: int | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Execute a skill through the allowlisted executor."""
        try:
            skill = repository.get_version(UUID(skill_id), version)
            result = executor.execute(
                skill.skill_id,
                skill.version,
                skill.workflow,
                inputs,
                dry_run=dry_run,
            )
            repository.record_execution(result)
            if result.ok:
                return _ok({"execution": result.model_dump(mode="json")})
            error = result.error
            return _error(
                error.code if error else "EXECUTION_FAILED",
                error.message if error else "Execution failed",
                error.details if error else {},
            )
        except KeyError as exc:
            return _error("NOT_FOUND", str(exc))
        except Exception as exc:
            return _error("EXECUTION_FAILED", str(exc))

    @mcp.tool()
    def verify_skill(
        skill_id: str,
        test_cases: list[dict[str, Any]],
        version: int | None = None,
    ) -> dict[str, Any]:
        """Verify every test case and mark the version verified on success."""
        try:
            skill = repository.get_version(UUID(skill_id), version)
            cases = [VerificationCase.model_validate(case) for case in test_cases]
            report = verifier.verify(skill.skill_id, skill.version, skill.workflow, cases)
            repository.record_verification(report)
            return _ok({"verification": report.model_dump(mode="json")})
        except KeyError as exc:
            return _error("NOT_FOUND", str(exc))
        except Exception as exc:
            return _error("VALIDATION_ERROR", str(exc))

    return mcp


def main() -> None:
    create_mcp_server().run(transport="stdio")


if __name__ == "__main__":
    main()
