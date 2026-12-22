# 0001. One file per mention

- Status: proposed
- Date: 2026-12-22
- Proposed by: Claude Code
- Accepted by: pending

## Context

The owner asked for the approach with the cleanest Git diffs. Other repositories need a single JSON file, and GitHub shows `README.md` without running anything.

## Decision

Each mention is one JSON file in `data/mentions/`. `scripts/build_readme.py` compiles them into `data/mentions.json`, `README.md` and `.lycheeignore`, and the three are committed.

## Alternatives considered

- Only `data/mentions.json`, edited directly. It is simpler, but two branches that add a mention conflict in the same lines.
- YAML files. They are easier to write by hand, but need another dependency and read dates as objects instead of text.

## Consequences

Adding a mention creates one file and never touches another record. Generated files are in Git, so the CI checks that they match. If two branches conflict in a generated file, rebuild it. To undo this, keep `data/mentions.json` and make it the source.
