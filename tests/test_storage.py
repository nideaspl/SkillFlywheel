from skillflywheel.contracts import (
    SkillDraft,
    VerificationReport,
    WorkflowSpec,
)
from skillflywheel.storage import SQLiteRepository


def test_immutable_versioning(tmp_path) -> None:
    repository = SQLiteRepository(tmp_path / "registry.db")
    draft = SkillDraft(
        name="Test skill",
        workflow=WorkflowSpec(),
    )
    first = repository.save_version(draft)
    second = repository.save_version(draft, first.skill_id)
    assert first.version == 1
    assert second.version == 2
    assert repository.get_version(first.skill_id, 1).checksum == first.checksum


def test_activation_keeps_only_one_active_version(tmp_path) -> None:
    repository = SQLiteRepository(tmp_path / "registry.db")
    draft = SkillDraft(name="Test skill", workflow=WorkflowSpec())
    first = repository.save_version(draft)
    repository.record_verification(
        VerificationReport(
            skill_id=first.skill_id,
            version=first.version,
            passed=True,
            cases=[],
        )
    )
    repository.activate(first.skill_id, first.version)

    second = repository.save_version(draft, first.skill_id)
    repository.record_verification(
        VerificationReport(
            skill_id=second.skill_id,
            version=second.version,
            passed=True,
            cases=[],
        )
    )
    repository.activate(second.skill_id, second.version)

    assert repository.get_version(first.skill_id, first.version).status == "verified"
    assert repository.get_version(second.skill_id, second.version).status == "active"
