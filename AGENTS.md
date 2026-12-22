# Agent instructions

- Keep the repository local-first and single-user.
- Use Pydantic models and repository protocols; do not access SQLite directly from
  MCP tools or dashboard views.
- Never execute generated Python, shell code, or arbitrary Pandas expressions.
- Never add dynamic skill invocation or code execution; `skill.call` must resolve
  only pinned registry versions through the allowlisted executor.
- Never hard-code credentials. Read API keys only from environment variables.
- External calls must remain disabled by default.
- Never fabricate benchmark measurements.
- Preserve immutable skill versions.
- Add tests for every new operation or safety rule.
- Run the smallest relevant test command, then `python -m pytest`.
- Keep `SPEC.md` normative and `PLANS.md` implementation-oriented.

