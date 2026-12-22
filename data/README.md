# data

Source of truth of the archive.

- Goes here: `mentions/`, with one JSON file per publication, and `config.json`, with the name, GitHub user and language of the page, and the names and sites of the automatic search.
- Generated here: `mentions.json`, every record in one list, newest first. Other repositories read this file. Do not edit it by hand.
- Does not go here: screenshots and PDFs (`assets/`).
- Naming: `mentions/YYYY-MM-slug.json`, the same as the `id` of the record.

To read the data from another project:

```text
https://raw.githubusercontent.com/SVN11X/featured-in/main/data/mentions.json
```

Use `subject` to choose: `owner` names or shows the owner, and `club` is only about the UTEM Robotics Club. A CV should read only `owner`.

The paths under `assets` in each record are relative to the repository root.
