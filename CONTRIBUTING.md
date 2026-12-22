# Contributing

Thank you for contributing to SkillFlywheel.

## Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install -e ".[dev]"
```

## Validation

```bash
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m build
python -m twine check dist/*
```

## Required practices

- Keep workflows declarative and generated code out of the executor.
- Add tests for every new operation, safety rule, or public contract change.
- Update `SPEC.md` before changing a public interface.
- Never hard-code credentials or add external calls to the default test path.
- Never fabricate benchmark measurements.
- Keep the dashboard read-only and local-only.
- Use focused, surgical changes.

## Reporting security issues

Use the private reporting process described in `SECURITY.md`. Do not open a
public issue for a suspected vulnerability.
