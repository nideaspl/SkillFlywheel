# Security policy

## Reporting a vulnerability

Please report suspected vulnerabilities privately through GitHub Security
Advisories for this repository. Do not open a public issue for a security
vulnerability.

Include:

- Affected component and version
- Reproduction steps
- Expected and actual behavior
- Impact assessment
- Any relevant logs, with secrets removed

Do not test vulnerabilities against systems you do not own or lack explicit
permission to assess.

## Security boundaries

SkillFlywheel is a local-first MVP. It does not execute generated Python,
JavaScript, shell code, or arbitrary expressions. MCP uses stdio transport,
and the dashboard binds to localhost.

External provider calls are disabled by default. API keys must come from
environment variables and must not be committed or logged.
