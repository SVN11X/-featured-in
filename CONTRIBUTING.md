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

1. Save a screenshot or a PDF of the publication.
2. Run the command and answer the questions. Press Enter to accept the value in brackets. It also asks the Wayback Machine for a copy, except for LinkedIn, Instagram and Facebook, which show it a login page.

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

## Search automatically

Every Monday a workflow searches the UTEM sites and your Google Alerts, and opens an issue for each new page. For each issue, do one of these:

- It is about you: run `python scripts/add_mention.py --from-issue NUMBER`, commit and push. The command closes the issue.
- It is not: close the issue. That page is never proposed again.

The issues are public, like the repository. To search now, run the workflow by hand:

```powershell
gh workflow run find-mentions.yml
```

### Cover social networks, once

LinkedIn, Instagram and Facebook forbid robots, so the search uses Google Alerts, which is free. It finds only public posts that Google indexed.

1. Open `https://www.google.com/alerts` and create one alert for each of these searches. In "Show options", choose "Deliver to: RSS feed" and "How many: All results".

   ```text
   "Sebastián Valderas" (UTEM OR robótica OR robot OR PwC)
   "Sebastián Valderas" site:linkedin.com/posts
   "Sebastián Valderas" site:instagram.com
   "Sebastián Valderas" site:facebook.com
   "Sebastián Valderas" site:youtube.com
   ```

2. Copy the address of each RSS icon.
3. Run this command and paste the addresses in one line, separated by spaces. They stay in a GitHub secret, a value that nobody can read later.

   ```powershell
   gh secret set ALERT_FEEDS
   ```

GitHub pauses scheduled workflows after 60 days without changes in a public repository. It sends an email, and the Actions tab has a button to turn it on again.

## Add the missing archived copies

The Wayback Machine sometimes does not answer. This command tries again with every publication that has no copy:

```powershell
python scripts/archive_mentions.py
```

## Edit or remove a publication

Edit or delete its file in `data/mentions/`. If you delete it, delete its folder in `assets/` too. Then rebuild:

```powershell
python scripts/build_readme.py
```

If you edit a file on the GitHub website, a workflow rebuilds the page after the change reaches `main`. A pull request with outdated files fails the CI, so rebuild before you open one.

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
