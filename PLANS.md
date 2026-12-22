# Implementation plan

## Completed foundation

- Contracts and Pydantic models
- SQLite registry
- Declarative safe executor
- MCP server
- Provider adapter interfaces
- Offline extraction fixture
- Benchmark formulas
- Local dashboard
- CSV demo and focused tests
- Declarative `skill.call` composition with exact version pinning,
  verified/active child enforcement, cycle/depth/call limits, and nested tracing

## Next milestones

1. Freeze operation argument schemas and add schema-version migrations.
2. Add MCP SDK client integration tests.
3. Expand operation coverage and safety tests.
4. Add provider usage and pricing snapshot persistence.
5. Add benchmark baseline adapters and measured sample collection.
6. Add richer dashboard views and explicit `N/A` states.
7. Add composition visualization and dependency inspection.

## Validation

```bash
python -m pytest
python -m ruff check .
python -m ruff format --check .
```

