# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/2.0.0/) and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Mention records with a JSON Schema, local backups and a compiled `data/mentions.json`.
- A `subject` for each mention, so the page and other repositories tell the owner apart from the club.
- Automatic copy in the Wayback Machine for each new mention, and a command for the missing ones.
- Commands to add, validate and render mentions.
- Generated README with highlights, a list by year and a separate list about the club, in English or Spanish.
- CI, automatic README updates on `main` and an issue form for new mentions.
- Four UTEM publications from 2022 and 2023, and three about the results of its Robotics Club.
- Weekly search of UTEM sites and Google Alerts that opens an issue for each new page. It ignores accents and tries again when a site does not answer.
