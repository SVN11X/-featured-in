# Contributing

Short guide to keep this archive up to date. The commands are for Windows PowerShell, run from the repository folder.

## Set up once

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

In a new terminal, run only the second line.

## Add a publication

1. Save a screenshot or a PDF of the publication. Optionally, save the link in `https://web.archive.org/save` and copy the archived address.
2. Run the command and answer the questions. Press Enter to accept the value in brackets.

   ```powershell
   python scripts/add_mention.py
   ```

3. Commit and push. The command already validated the data and rebuilt `README.md`.

   ```powershell
   git add .
   git commit -m "feat: add mention"
   git push
   ```

Before you commit a screenshot, check that it shows no private data, such as messages, phone numbers or email addresses. This repository is public. Keep each file under 5 MB.

## Add it from the phone

Open a "New mention" issue with the link. Later, on the computer, use its answers as defaults. This needs the GitHub CLI. Download the images attached to the issue first.

```powershell
python scripts/add_mention.py --from-issue 12
```

## Edit or remove a publication

Edit or delete its file in `data/mentions/`. If you delete it, delete its folder in `assets/` too. Then rebuild:

```powershell
python scripts/build_readme.py
```

If you edit a file on the GitHub website, a workflow rebuilds the page after the change reaches `main`. A pull request with outdated files fails the CI, so rebuild before you open one.

## Remove the example data

```powershell
Remove-Item data/mentions/*-example-*.json
Remove-Item assets/*/*-example-* -Recurse
python scripts/build_readme.py
```

## Change the name or language of the page

Edit `data/config.json` and rebuild. `language` accepts `en` or `es`. The titles and summaries stay as you wrote them.

## Check everything

```powershell
ruff check .
ruff format --check .
python scripts/validate.py
pytest
python scripts/build_readme.py --check
```

`python scripts/validate.py --check-urls` also requests every link. LinkedIn (HTTP 999), Instagram (HTTP 429 or a login page) and other blocked requests are only warnings. A dead link (HTTP 404 or 410) is an error only when the record has no backup. The CI does not run this option.
