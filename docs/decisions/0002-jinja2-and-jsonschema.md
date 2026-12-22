# 0002. Jinja2 and jsonschema as the only runtime dependencies

- Status: proposed
- Date: 2026-12-22
- Proposed by: the owner, in the request that created the repository
- Accepted by: pending

## Context

The owner asked for a Jinja2 template, validation with JSON Schema Draft 2020-12 and minimal dependencies.

## Decision

Use Jinja2 to render and jsonschema to validate. pytest and Ruff are only for development. `requirements.txt` pins every version and is generated from `pyproject.toml`.

## Alternatives considered

The standard library alone. It has no JSON Schema validator, and building the page with string code is harder to change than a template.

## Consequences

Other tools can use the same schema. To update versions, run `uv pip compile pyproject.toml --extra dev --universal --python-version 3.11 -o requirements.txt`.
