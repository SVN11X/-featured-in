# How it works

<!-- An AI tool may draft this file from the real code, never from a guess. It stays a draft until the owner confirms it. Update it in the same change that alters the main flow. Paths in backticks must exist: the check reads them. -->

Status: draft.

## From start to finish

```mermaid
flowchart LR
  sources[UTEM sites and Google Alerts] --> find[find_mentions.py]
  find -- one per page --> issue[New mention issue]
  issue -. defaults .-> add[add_mention.py]
  add --> records[data/mentions/*.json]
  add --> assets[assets/YYYY/id/]
  records --> validate[validate.py]
  assets --> validate
  validate --> build[build_readme.py]
  build --> readme[README.md]
  build --> json[data/mentions.json]
  build --> ignore[.lycheeignore]
```

1. Every Monday, `scripts/find_mentions.py` searches the sources and opens an issue for each new page. The owner can also open one by hand.
2. The owner closes the issue to discard it, or runs `scripts/add_mention.py` and answers the questions.
3. It asks the Wayback Machine for a copy, copies the backups, writes one record and validates all the data. If something fails, it removes what it created.
4. It rebuilds the generated files.
5. In a pull request, the CI fails if a generated file does not match the data. On `main`, a workflow rebuilds and commits it.

## Parts

- `data/mentions/`: one file per publication, the only place to edit.
- `schemas/mention.schema.json`: the shape of a record.
- `scripts/archive_mentions.py`: finds or requests the Wayback Machine copies.
- `scripts/validate.py`: the schema, plus unique ids, matching names and assets that exist.
- `scripts/build_readme.py`: writes the README, the compiled JSON and the list of links that the standard's link checker must skip.
- `scripts/find_mentions.py`: the automatic search. `data/config.json` holds the names, sites and exclusions.
- `.github/workflows/find-mentions.yml`: runs the search every week.
- `templates/README.md.j2`: the design of the page.
- `.github/workflows/ci.yml`: runs every check.
- `.github/workflows/update-readme.yml`: repairs the generated files on `main`.

## Where to start reading

`scripts/build_readme.py`, because it connects the data with the page.

## Run it and check it

`python scripts/build_readme.py` builds the page. `pytest` proves that the scripts work.

## Not covered

- It does not open LinkedIn, Instagram or Facebook. It only sees the posts that Google indexed, which are a small part (`docs/decisions/0003-search-without-scraping.md`).
- It does not take screenshots. It asks the Wayback Machine for a copy, but that site can refuse or be slow.
- It does not resize or compress images.
- It does not turn an issue into a record without the owner, because anyone can open an issue in a public repository.
- If `main` only accepts pull requests, `update-readme.yml` cannot push. Pull requests must then arrive already rebuilt, which the CI enforces.
