# 0003. Search social networks through Google Alerts, without scraping

- Status: proposed
- Date: 2026-12-22
- Proposed by: Claude Code
- Accepted by: pending

## Context

The owner wants an automatic search that includes Instagram, Facebook and LinkedIn. These networks forbid robots and ask for a login, and their official interfaces do not search posts by the name of a person.

## Decision

A weekly workflow reads the search of the UTEM sites and the RSS feeds of Google Alerts. It opens one issue for each new page, and the owner decides. The issues are the only memory of what was already proposed.

## Alternatives considered

- Robots that log in with the owner's account. They break the rules of the networks and can get the account blocked.
- Bing results as RSS. In a test they had no relation to the search, and its `robots.txt` forbids it.
- Google Custom Search. It is closed to new customers and ends on January 1, 2027.
- The official Instagram interface, which lists the posts that tag an account. It needs a professional account, and the owner keeps a private one for now.
- Paid search interfaces, such as Brave Search. They need a card and a key. They remain an option if Google Alerts finds too little.
- Adding the pages without review. Other people have the same name, so a person must confirm.

## Consequences

It is free and safe for the accounts, but finds only what Google indexed, and Google Alerts reports only new pages. Private posts, stories and most of Instagram stay out, so the owner adds those by hand. To undo this, delete the workflow, the script and its tests.
