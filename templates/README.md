# templates

What `scripts/build_readme.py` uses to write the main README.

- Goes here: `README.md.j2`, the Jinja2 template (text with slots that the script fills), and `labels.json`, the visible words in each language.
- Does not go here: data about publications (`data/`).
- Naming: the name of the generated file plus `.j2`.
