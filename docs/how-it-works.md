# How it works

<!-- An AI tool may draft this file from the real code, never from a guess. It stays a draft until the owner confirms it. Update it in the same change that alters the main flow. Paths in backticks must exist: the check reads them. -->

Status: draft.

## From start to finish

```mermaid
flowchart LR
  issue[New mention issue] -. defaults .-> add[add_mention.py]
  add --> records[data/mentions/*.json]
  add --> assets[assets/YYYY/id/]
  records --> validate[validate.py]
  assets --> validate
  validate --> build[build_readme.py]
  build --> readme[README.md]
  build --> json[data/mentions.json]
  build --> ignore[.lycheeignore]
```

1. The owner runs `scripts/add_mention.py` and answers the questions.
2. It copies the backups, writes one record and validates all the data. If something fails, it removes what it created.
3. It rebuilds the generated files.
4. In a pull request, the CI fails if a generated file does not match the data. On `main`, a workflow rebuilds and commits it.

## Parts

- `data/mentions/`: one file per publication, the only place to edit.
- `schemas/mention.schema.json`: the shape of a record.
- `scripts/validate.py`: the schema, plus unique ids, matching names and assets that exist.
- `scripts/build_readme.py`: writes the README, the compiled JSON and the list of links that the standard's link checker must skip.
- `templates/README.md.j2`: the design of the page.
- `.github/workflows/ci.yml`: runs every check.
- `.github/workflows/update-readme.yml`: repairs the generated files on `main`.

## Where to start reading

`scripts/build_readme.py`, because it connects the data with the page.

## Run it and check it

`python scripts/build_readme.py` builds the page. `pytest` proves that the scripts work.

## Not covered

- It does not take screenshots or save pages in the Wayback Machine.
- It does not resize or compress images.
- It does not turn an issue into a record without the owner, because anyone can open an issue in a public repository.
- If `main` only accepts pull requests, `update-readme.yml` cannot push. Pull requests must then arrive already rebuilt, which the CI enforces.
