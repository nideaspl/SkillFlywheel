# SkillFlywheel specification

## Workflow contract

A workflow is JSON data with `schema_version`, `inputs`, `steps`, `outputs`, and
`limits`. It may contain only registered operations and typed `$ref` values.

The MVP rejects:

- unknown operations
- code or callable fields
- arbitrary expressions
- shell commands
- dynamic imports
- absolute paths outside the configured work directory

## Operations

Initial allowlist:

- `csv.read`
- `csv.write`
- `dataframe.select`
- `dataframe.filter`
- `dataframe.rename`
- `dataframe.drop_nulls`
- `dataframe.group_by`
- `dataframe.sort`
- `dataframe.add_constant`
- `dataframe.multiply_columns`
- `skill.call` — invoke a pinned, verified/active skill version

`skill.call` arguments:

- `skill_id`: static UUID
- `version`: exact positive integer
- `inputs`: mapping of child input names to literals or `$ref` values

Composition rules:

- Child skills must be verified or active.
- Exact versions are pinned.
- Cycles, excessive nesting, and excessive nested calls are rejected.
- Child outputs are referenced as `steps.<step-id>.outputs.<output-name>`.
- Generated code is never executed.

## MCP tools

All tools return:

```json
{"ok": true, "data": {}, "error": null}
```

or:

```json
{"ok": false, "data": null, "error": {"code": "ERROR_CODE", "message": "...", "details": {}}}
```

Tools:

- `search_skills(query, tags, limit)`
- `save_skill(name, description, tags, workflow, source, skill_id)`
- `get_skill(skill_id, version)`
- `execute_skill(skill_id, version, inputs, dry_run)`
- `verify_skill(skill_id, version, test_cases)`

## Versioning

The first save creates skill version 1. Subsequent saves create a new immutable
version. A version is `candidate`, `verified`, `active`, or `disabled`.
Verification does not automatically activate a version.

## Safety

Execution is bounded by step count, row count, input/output bytes, columns,
and timeout. Files are constrained to the configured work directory.

## Benchmarking

Savings are calculated only from measured values:

```text
1 - skill_measurement / baseline_measurement
```

Missing or zero baseline measurements produce `null`, never a fabricated value.

