from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from .contracts import (
    BenchmarkSample,
    ExecutionResult,
    SkillDraft,
    SkillVersion,
    VerificationReport,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS skills (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    tags_json TEXT NOT NULL,
    active_version_id TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS skill_versions (
    id TEXT PRIMARY KEY,
    skill_id TEXT NOT NULL REFERENCES skills(id),
    version INTEGER NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    tags_json TEXT NOT NULL,
    workflow_json TEXT NOT NULL,
    checksum TEXT NOT NULL,
    status TEXT NOT NULL,
    source TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(skill_id, version)
);
CREATE VIRTUAL TABLE IF NOT EXISTS skill_search USING fts5 (
    skill_id UNINDEXED,
    version UNINDEXED,
    name,
    description,
    tags
);
CREATE TABLE IF NOT EXISTS executions (
    id TEXT PRIMARY KEY,
    skill_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    ok INTEGER NOT NULL,
    outputs_json TEXT NOT NULL,
    trace_json TEXT NOT NULL,
    latency_ms INTEGER NOT NULL,
    input_digest TEXT NOT NULL,
    output_digest TEXT NOT NULL,
    error_json TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS verification_runs (
    id TEXT PRIMARY KEY,
    skill_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    passed INTEGER NOT NULL,
    report_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS task_successes (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    successful INTEGER NOT NULL,
    event_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS benchmark_samples (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    case_id TEXT NOT NULL,
    sample_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


class SQLiteRepository:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._connect()
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA busy_timeout = 30000")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(SCHEMA)
            connection.execute("INSERT OR IGNORE INTO schema_migrations(version) VALUES (1)")

    def save_version(self, draft: SkillDraft, skill_id: UUID | None = None) -> SkillVersion:
        with self._connect() as connection:
            if skill_id is None:
                skill_id = uuid4()
                connection.execute(
                    """
                    INSERT INTO skills(id,name,description,tags_json,created_at,updated_at)
                    VALUES(?,?,?,?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
                    """,
                    (
                        str(skill_id),
                        draft.name,
                        draft.description,
                        json.dumps(draft.tags),
                    ),
                )
            else:
                row = connection.execute(
                    "SELECT id FROM skills WHERE id=?", (str(skill_id),)
                ).fetchone()
                if row is None:
                    raise KeyError(f"skill not found: {skill_id}")

            version = connection.execute(
                "SELECT COALESCE(MAX(version),0)+1 FROM skill_versions WHERE skill_id=?",
                (str(skill_id),),
            ).fetchone()[0]
            workflow_json = draft.workflow.model_dump_json()
            checksum = hashlib.sha256(workflow_json.encode()).hexdigest()
            version_id = uuid4()
            created_at = datetime.now(UTC)
            connection.execute(
                """
                INSERT INTO skill_versions(
                    id,skill_id,version,name,description,tags_json,workflow_json,
                    checksum,status,source,created_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    str(version_id),
                    str(skill_id),
                    version,
                    draft.name,
                    draft.description,
                    json.dumps(draft.tags),
                    workflow_json,
                    checksum,
                    "candidate",
                    draft.source,
                    created_at.isoformat(),
                ),
            )
            connection.execute(
                """
                INSERT INTO skill_search(skill_id,version,name,description,tags)
                VALUES(?,?,?,?,?)
                """,
                (
                    str(skill_id),
                    version,
                    draft.name,
                    draft.description,
                    " ".join(draft.tags),
                ),
            )
            connection.execute(
                "UPDATE skills SET updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (str(skill_id),),
            )
            return SkillVersion(
                id=version_id,
                skill_id=skill_id,
                version=version,
                name=draft.name,
                description=draft.description,
                tags=draft.tags,
                workflow=draft.workflow,
                checksum=checksum,
                status="candidate",
                source=draft.source,
                created_at=created_at,
            )

    def get_version(self, skill_id: UUID, version: int | None = None) -> SkillVersion:
        with self._connect() as connection:
            if version is None:
                row = connection.execute(
                    """
                    SELECT sv.* FROM skills s
                    JOIN skill_versions sv ON sv.id=s.active_version_id
                    WHERE s.id=?
                    """,
                    (str(skill_id),),
                ).fetchone()
                if row is None:
                    row = connection.execute(
                        """
                        SELECT * FROM skill_versions
                        WHERE skill_id=? AND status='verified'
                        ORDER BY version DESC LIMIT 1
                        """,
                        (str(skill_id),),
                    ).fetchone()
                if row is None:
                    row = connection.execute(
                        """
                        SELECT * FROM skill_versions
                        WHERE skill_id=?
                        ORDER BY version DESC LIMIT 1
                        """,
                        (str(skill_id),),
                    ).fetchone()
            else:
                row = connection.execute(
                    """
                    SELECT * FROM skill_versions
                    WHERE skill_id=? AND version=?
                    """,
                    (str(skill_id), version),
                ).fetchone()
        if row is None:
            raise KeyError(f"skill version not found: {skill_id} v{version}")
        return self._skill_version(row)

    def _skill_version(self, row: sqlite3.Row) -> SkillVersion:
        from .contracts import WorkflowSpec

        return SkillVersion(
            id=UUID(row["id"]),
            skill_id=UUID(row["skill_id"]),
            version=row["version"],
            name=row["name"],
            description=row["description"],
            tags=json.loads(row["tags_json"]),
            workflow=WorkflowSpec.model_validate_json(row["workflow_json"]),
            checksum=row["checksum"],
            status=row["status"],
            source=row["source"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def search(self, query: str, tags: list[str], limit: int) -> list[dict[str, Any]]:
        escaped = '"' + query.replace('"', '""') + '"'
        tag_filter = set(tags)
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT skill_id, version, name, description, tags
                FROM skill_search WHERE skill_search MATCH ?
                ORDER BY bm25(skill_search)
                LIMIT ?
                """,
                (escaped, max(limit, 1)),
            ).fetchall()
        results = []
        for row in rows:
            row_tags = set(row["tags"].split())
            if tag_filter and not tag_filter.issubset(row_tags):
                continue
            results.append(
                {
                    "skill_id": row["skill_id"],
                    "version": row["version"],
                    "name": row["name"],
                    "description": row["description"],
                    "tags": row["tags"].split(),
                }
            )
        return results

    def activate(self, skill_id: UUID, version: int) -> None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id,status FROM skill_versions
                WHERE skill_id=? AND version=?
                """,
                (str(skill_id), version),
            ).fetchone()
            if row is None or row["status"] != "verified":
                raise ValueError("only verified versions can be activated")
            connection.execute(
                """
                UPDATE skill_versions SET status='verified'
                WHERE skill_id=? AND status='active'
                """,
                (str(skill_id),),
            )
            connection.execute(
                "UPDATE skill_versions SET status='active' WHERE id=?",
                (row["id"],),
            )
            connection.execute(
                "UPDATE skills SET active_version_id=? WHERE id=?",
                (row["id"], str(skill_id)),
            )

    def record_execution(self, result: ExecutionResult) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO executions(
                    id,skill_id,version,ok,outputs_json,trace_json,latency_ms,
                    input_digest,output_digest,error_json,created_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    str(result.id),
                    str(result.skill_id),
                    result.version,
                    int(result.ok),
                    json.dumps(result.outputs),
                    json.dumps(result.trace),
                    result.latency_ms,
                    result.input_digest,
                    result.output_digest,
                    result.error.model_dump_json() if result.error else None,
                    result.created_at.isoformat(),
                ),
            )

    def record_verification(self, report: VerificationReport) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO verification_runs(id,skill_id,version,passed,report_json,created_at)
                VALUES(?,?,?,?,?,?)
                """,
                (
                    str(report.id),
                    str(report.skill_id),
                    report.version,
                    int(report.passed),
                    report.model_dump_json(),
                    report.created_at.isoformat(),
                ),
            )
            if report.passed:
                connection.execute(
                    """
                    UPDATE skill_versions SET status='verified'
                    WHERE skill_id=? AND version=? AND status='candidate'
                    """,
                    (str(report.skill_id), report.version),
                )

    def list_skills(self) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT s.id,s.name,s.description,s.tags_json,
                       sv.version AS active_version,sv.status
                FROM skills s
                LEFT JOIN skill_versions sv ON sv.id=s.active_version_id
                ORDER BY s.updated_at DESC
                """
            ).fetchall()
        return [
            {
                "skill_id": row["id"],
                "name": row["name"],
                "description": row["description"],
                "tags": json.loads(row["tags_json"]),
                "active_version": row["active_version"],
                "status": row["status"],
            }
            for row in rows
        ]

    def list_executions(self) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM executions ORDER BY created_at DESC"
            ).fetchall()
        return [
            {
                "id": row["id"],
                "skill_id": row["skill_id"],
                "version": row["version"],
                "ok": bool(row["ok"]),
                "latency_ms": row["latency_ms"],
                "input_digest": row["input_digest"],
                "output_digest": row["output_digest"],
                "error": json.loads(row["error_json"]) if row["error_json"] else None,
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def save_benchmark(self, sample: BenchmarkSample) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO benchmark_samples(id,run_id,case_id,sample_json,created_at)
                VALUES(?,?,?,?,?)
                """,
                (
                    str(sample.id),
                    str(sample.run_id),
                    sample.case_id,
                    sample.model_dump_json(),
                    sample.created_at.isoformat(),
                ),
            )

    def list_benchmarks(self) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT sample_json FROM benchmark_samples ORDER BY created_at DESC"
            ).fetchall()
        return [json.loads(row["sample_json"]) for row in rows]
