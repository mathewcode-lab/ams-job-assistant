# How it works (in plain English)

This page explains every part of the project, so I can explain it in an interview.

## The big picture

1. **Find** (`ams-assistant find`): open the portal, collect the links of all ads, open each *new* ad, decide, save.
2. **Apply** (`ams-assistant apply`): take the ads that are READY, build one email each, show a preview.
   Only with `--send` (and `enabled = true`) the emails go out.

## Data that flows through the program

- `Job` (in `models.py`): one ad: title, order number, full text, mailto links, other links.
- `Decision` (in `models.py`): the result for one ad. Status is one of:
  - `READY`: suitable and there is an email address
  - `ONLINE`: suitable, but the ad says to apply on another website
  - `NO_CONTACT`: suitable, but there is no way to apply by email
  - `SKIP`: not suitable (the reason is saved)
  - `IRRELEVANT`: the title does not fit any of my CV profiles

## The modules

**`scraper.py`** uses *Playwright*, a program that controls a real browser. The portal builds its pages with
JavaScript, so a simple download of the page would be empty. The scraper goes through the result pages
("page 1, 2, 3 ..."), collects links, then opens every ad. It retries slow pages three times.
Images and fonts are blocked to make it faster.

**`filters.py`** contains the rules. Most rules are *regular expressions*, patterns that find text.
Examples: `"Führerschein B"` and `"Klasse B"` mean the same, so there are several patterns for the licence.
Each rule is a small function, so each one can be tested alone. The important decisions are in `evaluate_job()`,
which runs the rules in a fixed order.

**`cv_picker.py`** looks at the job title and returns the first CV profile whose keywords appear in it.
The order in `config.toml` is the priority.

**`emailer.py`** builds the email from a template and attaches the CV.
Before it attaches anything it checks the PDF (starts with `%PDF-`, ends with `%%EOF`, not tiny).
This check exists because, during development, some emails went out with an **empty** CV file. A bug like that
cannot happen again now. The sending function waits a random time between emails.

**`storage.py`** keeps the memory in two CSV files: `jobs.csv` (every ad that was evaluated) and
`applications.csv` (every email that was sent). CSV was chosen because I can open it in a spreadsheet.

**`pipeline.py`** connects the parts. `prepare_applications()` is the safety centre: it skips jobs that were
already used, skips addresses that got an email recently, and keeps only one email per address in a batch.

**`cli.py`** is the command line (`argparse`): `find`, `apply`, `report`.

## Why the rules look like this

- *Own car needed* is skipped, but *"PKW von Vorteil"* (a car is an advantage) is not, because "an advantage"
  is not a requirement. The code looks at the words around the match.
- A "mailto" link with no address exists on every ad (the "share this job" button). A bug where this empty link
  was used as the contact made the first version skip good jobs. A test now protects this case.
- "Krankenhaus" contains "Kran" (crane). The crane rule has an exception for it.

## Questions I should be ready for

- *Why a real browser and not `requests`?* The page is rendered by JavaScript.
- *How do you avoid sending twice?* Job already in the log, address rules (days and total), one per batch.
- *What was the hardest bug?* Empty CV attachments, and the empty "share" mailto link.
- *What would you improve?* Scraper robustness, more tests, a job-market analysis with charts.
- *What did the AI do and what did you do?* The AI wrote much of the code; I defined the rules, tested on the real
  portal, found the bugs, and I am learning to read and change every module.
