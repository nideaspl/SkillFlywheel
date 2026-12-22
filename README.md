# SkillFlywheel

<p align="center">
  <strong>Turn successful tasks into reusable, safe, composable skills.</strong>
</p>

<p align="center">
  Local-first · MCP-native · Declarative workflows · SQLite registry · No generated code execution
</p>

---

SkillFlywheel is a local-first MVP for building a reusable skill library around
structured workflows.

Save a workflow once, search it later, verify it with test cases, execute it
through an allowlisted engine, and compose verified skills into larger workflows.
The current MVP is designed for CSV/data-processing tasks and runs entirely on
your machine unless you explicitly enable a provider adapter.

> **MVP status:** The repository currently demonstrates reusable CSV workflows,
> MCP tools, immutable registry versions, verification, and skill composition.
> It is not a hosted marketplace or a public deployment.

## Why SkillFlywheel?

Most agents regenerate the same workflow repeatedly. SkillFlywheel gives them a
local, inspectable library:

- **Reusable:** Save a successful workflow as an immutable version.
- **Discoverable:** Search skills by name, description, and tags.
- **Verifiable:** Run test cases before promoting a version.
- **Composable:** Call one verified skill from another with exact version pinning.
- **Safe:** Workflows are JSON data. No generated Python, JavaScript, or shell
  source is executed.
- **Local-first:** SQLite is the registry and MCP uses stdio transport.
- **Observable:** Inspect skills, executions, and measured benchmark samples in
  a localhost-only Streamlit dashboard.

## What is included?

| Area | MVP capability |
| --- | --- |
| Registry | Immutable skill versions in SQLite |
| Search | SQLite FTS5 search by name, description, and tags |
| MCP | `search_skills`, `save_skill`, `get_skill`, `execute_skill`, `verify_skill` |
| Execution | Declarative JSON workflows with an allowlisted Pandas operation registry |
| Composition | `skill.call` with exact version pinning and nested traces |
| Verification | Test cases run against a saved workflow before `verified` status |
| Extraction | Deterministic fixture adapter plus OpenAI/Anthropic adapter interfaces |
| Benchmarking | Measured token, cost, latency, and correctness schemas |
| Dashboard | Local Streamlit views for skills, history, and measured savings |
| Demo | Offline reusable CSV filter/group/sort workflow |

## Cybersecurity use cases

SkillFlywheel is designed to turn repeated, authorized security workflows into
versioned declarative skills. The current MVP is intentionally limited to
CSV/data-processing operations, so the examples below describe the target
workflow shape rather than additional executable capabilities.

> **Authorization boundary:** Use these workflows only on systems you own or have
> explicit permission to assess. The MVP does not execute arbitrary commands,
> generated code, network probes, or exploit payloads.

### Vulnerability scanning orchestration

Save a workflow that:

1. Reads a vetted target manifest.
2. Filters targets by environment, ownership, and allowed scope.
3. Calls an approved scanner through a future allowlisted adapter.
4. Normalizes scanner output into a common schema.
5. Removes duplicate findings.
6. Writes a verified JSON/CSV findings artifact.

A later skill can consume the normalized findings and prioritize them by severity,
asset criticality, exploitability, and business impact.

### Evidence-driven proof-of-concept automation

For authorized testing, compose a proof-of-concept skill from smaller verified
steps:

- Validate target scope and authorization metadata.
- Prepare a non-destructive test input.
- Invoke a narrowly scoped, allowlisted PoC adapter.
- Capture exit status, timestamps, and sanitized evidence.
- Verify the expected result against a test case.
- Store the result without retaining secrets or raw credentials.

The MVP should never execute generated exploit code. A future PoC adapter should
be explicit, reviewed, and constrained to a specific approved operation.

### Security report generation

Compose a report skill that:

1. Reads normalized vulnerability findings.
2. Filters findings by severity or status.
3. Groups findings by asset, category, or CWE.
4. Sorts by risk priority.
5. Calculates summary counts.
6. Writes a CSV, Markdown, or JSON report through allowlisted writers.

The report skill can call a separate "normalize findings" skill and a separate
"summarize risk" skill, with exact versions pinned in the parent workflow.

### Alert triage and enrichment

Save reusable workflows for:

- Parsing SIEM/exported alert CSV files.
- Removing duplicate alerts.
- Grouping alerts by rule, host, account, or incident.
- Filtering known benign activity.
- Adding static risk labels or lookup values.
- Producing a triage queue for analyst review.

An enrichment step should use a reviewed allowlisted adapter rather than
arbitrary network requests.

### Incident response evidence collection

Use composable skills to produce a repeatable evidence package:

- Validate an incident identifier and approved scope.
- Read host or artifact manifests.
- Filter by time range and evidence type.
- Normalize timestamps and field names.
- Hash and label evidence records.
- Produce a chain-of-custody CSV or report.

The workflow should preserve source metadata and avoid copying secrets or
credentials into prompts, logs, or generated reports.

### Compliance and control validation

Create skills for recurring control checks:

- Read configuration-export CSV files.
- Check required settings against a fixed policy table.
- Group failures by control or asset.
- Produce remediation summaries.
- Generate evidence for audit review.

Policy comparisons should use explicit allowlisted operations. They should not
use expression languages or dynamically evaluated policy code.

### Threat intelligence normalization

Compose skills that:

- Read indicator exports from approved sources.
- Normalize domains, hashes, IPs, and URLs.
- Deduplicate indicators.
- Filter expired or invalid records.
- Group indicators by source or confidence.
- Produce a sanitized indicator feed.

Future adapters should validate indicator formats and prevent arbitrary network
access or unsafe parsing.

### Attack-surface inventory

Build a reusable inventory workflow that:

- Reads approved asset manifests.
- Removes stale or duplicate assets.
- Joins asset ownership and environment data.
- Filters by approved scan scope.
- Groups assets by business unit or criticality.
- Writes a scan-ready inventory.

This can be composed with a future approved scanner adapter, but the inventory
workflow itself remains local and declarative.

### Security benchmark and regression testing

Use the registry and verifier to:

- Store a known-good finding-normalization workflow.
- Run fixtures containing edge cases and malformed records.
- Compare output digests or expected records.
- Reject a candidate version when verification fails.
- Record execution history for later review.

This is useful for regression testing parsers, report generation, and policy
checks when scanner output formats change.

### Cybersecurity composition example

A larger authorized assessment skill could call three verified children:

```text
scope-validation
    -> normalize-findings
        -> generate-security-report
```

Conceptually, the parent workflow would contain:

```json
{
  "id": "normalize_findings",
  "op": "skill.call",
  "args": {
    "skill_id": "<verified-normalizer-skill-id>",
    "version": 1,
    "inputs": {
      "csv_path": {"$ref": "inputs.raw_findings_path"},
      "output_path": {"$ref": "inputs.normalized_findings_path"}
    }
  }
}
```

The report skill can then consume:

```text
steps.normalize_findings.outputs.report
```

### Required future security adapters

The following capabilities require reviewed, allowlisted adapters before they
can be added to executable workflows:

- Approved vulnerability scanner invocation
- Controlled PoC runner with a fixed operation contract
- SIEM or ticketing-system query adapters
- Threat-intelligence lookup adapters
- Signed evidence hashing and chain-of-custody output
- Report writers for Markdown, JSON, and PDF

Each adapter should define:

- Exact allowed inputs and outputs
- Scope and authorization checks
- Timeouts and resource limits
- Sanitized logging
- Secret handling
- Deterministic test fixtures
- Failure and retry behavior

These adapters must not expose a generic command, Python, shell, expression, or
network primitive.

## The core idea

A skill is a versioned, declarative workflow:

```json
{
  "schema_version": "1.0",
  "inputs": [
    {"name": "csv_path", "type": "csv_path", "required": true},
    {"name": "output_path", "type": "output_path", "required": true}
  ],
  "steps": [
    {
      "id": "read",
      "op": "csv.read",
      "args": {"path": {"$ref": "inputs.csv_path"}}
    },
    {
      "id": "completed",
      "op": "dataframe.filter",
      "args": {
        "data": {"$ref": "steps.read.data"},
        "column": "status",
        "operator": "eq",
        "value": "complete"
      }
    },
    {
      "id": "write",
      "op": "csv.write",
      "args": {
        "data": {"$ref": "steps.completed.data"},
        "path": {"$ref": "inputs.output_path"}
      }
    }
  ],
  "outputs": [
    {"name": "report", "ref": "steps.write.output"}
  ]
}
```

The executor resolves typed `$ref` values and invokes only registered operations.
It never calls `eval`, `exec`, a dynamic import, a shell, or arbitrary Pandas
expressions.

## Architecture

```text
MCP client / ChatGPT API client
          |
          | stdio
          v
   SkillFlywheel MCP server
          |
          v
  Application services
  ├── Registry / FTS5 search
  ├── Workflow verifier
  ├── Allowlisted executor
  ├── Skill composition
  ├── Extraction adapters
  └── Benchmark runner
          |
          v
       SQLite

Streamlit dashboard ──> read-only repository interfaces ──> SQLite
```

## Quick start

### 1. Create a virtual environment

Python 3.11 or newer is required.

```bash
cd /path/to/SkillFlywheel
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install -e ".[dev]"
```

On Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install -e ".[dev]"
```

### 2. Run the offline demo

```bash
python -m skillflywheel.demo
```

The demo:

- Creates fixture CSV data
- Saves a reusable regional-summary skill
- Searches and retrieves it
- Executes the allowlisted workflow
- Verifies the result
- Runs deterministic extraction
- Prints the resulting rows

It does not require API credentials or external network calls.

The fixture produces:

```csv
region,units
South,12
North,10
```

### 3. Run the tests

```bash
python -m pytest
python -m ruff check .
python -m ruff format --check .
```

## Use the MCP server

Start the server over stdio:

```bash
python -m skillflywheel.mcp_server
```

An MCP client can launch the server with:

```json
{
  "command": "/absolute/path/to/SkillFlywheel/.venv/bin/python",
  "args": ["-m", "skillflywheel.mcp_server"],
  "cwd": "/absolute/path/to/SkillFlywheel"
}
```

### MCP tools

| Tool | Purpose |
| --- | --- |
| `search_skills` | Search saved skills by query and tags |
| `save_skill` | Create a skill or append an immutable version |
| `get_skill` | Retrieve an active/latest verified version |
| `execute_skill` | Execute a pinned or active workflow |
| `verify_skill` | Run test cases and mark a version verified when all pass |

All tools return a consistent envelope:

```json
{
  "ok": true,
  "data": {},
  "error": null
}
```

Failures return a stable error code, message, and details object.

## Compose skills

SkillFlywheel supports declarative composition with `skill.call`:

```json
{
  "id": "regional_summary",
  "op": "skill.call",
  "args": {
    "skill_id": "7a9a79bf-6433-498e-a0c9-f9eeff1349e8",
    "version": 1,
    "inputs": {
      "csv_path": {"$ref": "inputs.csv_path"},
      "output_path": {"$ref": "inputs.summary_path"}
    }
  }
}
```

A later step can consume the child skill's output:

```text
steps.regional_summary.outputs.report
```

Composition rules:

- Child skill IDs and versions are static and exact.
- Child skills must be `verified` or `active`.
- Composition cycles are rejected.
- Nested depth and nested call count are bounded.
- Child traces are embedded in the parent execution trace.
- Generated code is never executed.

This provides Voyager-style reuse and composition without adopting Voyager's
generated-code execution model.

## Try it with the ChatGPT API

The repository includes a local MCP client that lets a ChatGPT model discover and
call the SkillFlywheel tools.

```bash
export OPENAI_API_KEY="..."
skillflywheel-openai-mcp
```

Choose another model:

```bash
skillflywheel-openai-mcp --model gpt-4o
```

Customize the local paths:

```bash
skillflywheel-openai-mcp \
  --workdir ./data/openai-mcp-demo \
  --db ./data/skillflywheel.db
```

The client starts the local MCP server over stdio, seeds the CSV workflow, and
asks the model to search, retrieve, and execute it.

> **Cost notice:** This command makes a real OpenAI API call and may incur
> charges. The test suite does not call external APIs.

## Open the dashboard

```bash
streamlit run src/skillflywheel/dashboard/app.py \
  --server.address 127.0.0.1 \
  --server.port 8501
```

Open:

```text
http://127.0.0.1:8501
```

The dashboard is read-only and binds to localhost. It displays:

- Saved skills
- Execution history
- Measured benchmark samples

## Safety model

SkillFlywheel treats generated workflows as data.

The MVP rejects:

- Unknown operations
- Code or callable fields
- Arbitrary expressions
- `eval`, `exec`, and dynamic imports
- Shell commands
- Paths outside the configured work directory
- Composition cycles
- Unverified child skills

Execution limits cover:

- Step count
- Nested depth
- Nested call count
- Rows
- Columns
- Input/output bytes
- Timeout

CSV writes are staged in temporary files and atomically published only after
success.

## Configuration

Copy the example environment file:

```bash
cp .env.example .env
```

| Variable | Default | Purpose |
| --- | --- | --- |
| `SKILLFLYWHEEL_DB_PATH` | `./data/skillflywheel.db` | SQLite registry |
| `SKILLFLYWHEEL_WORKDIR` | `./data/workdir` | Allowed execution directory |
| `SKILLFLYWHEEL_EXTERNAL_CALLS` | `false` | Enables provider adapters |
| `OPENAI_API_KEY` | unset | OpenAI credential |
| `ANTHROPIC_API_KEY` | unset | Anthropic credential |

API keys are read only from environment variables. Do not commit `.env`.

## Repository guide

| File | Purpose |
| --- | --- |
| [SPEC.md](SPEC.md) | Normative workflow, MCP, safety, and registry contracts |
| [PLANS.md](PLANS.md) | Implementation milestones and future work |
| [AGENTS.md](AGENTS.md) | Repository-wide agent instructions |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Development setup and contribution rules |
| [SECURITY.md](SECURITY.md) | Private vulnerability reporting policy |
| [CHANGELOG.md](CHANGELOG.md) | Public release history |
| [src/skillflywheel/mcp_server.py](src/skillflywheel/mcp_server.py) | MCP tool definitions |
| [src/skillflywheel/executor.py](src/skillflywheel/executor.py) | Allowlisted executor and composition engine |
| [src/skillflywheel/storage.py](src/skillflywheel/storage.py) | SQLite registry and history |
| [src/skillflywheel/openai_mcp_demo.py](src/skillflywheel/openai_mcp_demo.py) | ChatGPT-to-MCP demo client |
| [src/skillflywheel/demo.py](src/skillflywheel/demo.py) | Offline CSV demo |

## Roadmap

- More allowlisted data-processing operations
- Richer workflow schemas and input/output type checking
- First-class benchmark baseline collection
- Provider usage and pricing snapshot persistence
- Composition dependency visualization
- MCP SDK client integration tests
- Expanded safety and concurrency tests

## Contributing

Contributions should:

1. Keep generated workflows declarative.
2. Add tests for every new operation or safety rule.
3. Update [SPEC.md](SPEC.md) before changing a public contract.
4. Never add credentials or external calls to the default test path.
5. Never fabricate benchmark results.

Run the full validation commands before submitting changes.

## License

SkillFlywheel is available under the [MIT License](LICENSE).
