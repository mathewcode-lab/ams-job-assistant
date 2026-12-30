# AMS Job Assistant

![tests](https://github.com/YOUR-USERNAME/ams-job-assistant/actions/workflows/tests.yml/badge.svg)
![python](https://img.shields.io/badge/python-3.11%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)

A careful, command-line job-search assistant for the Austrian public employment portal (**AMS**).
It finds job ads for your area, filters out the ones that do not fit you, picks the right CV for each ad,
and prepares a personal application email. **Nothing is sent unless you switch sending on yourself.**

> Personal project by a first-year AI & Robotics student in Villach, Austria. Not affiliated with the AMS.

## Why I built it

I was looking for a student job in Villach. The AMS portal has hundreds of ads in German, and many of them
need things I do not have (a forklift licence, a truck licence, my own car, high German level).
Reading every ad by hand took hours, so I built a tool that does the boring part and leaves the decisions to me.

## What it does

| Step | What happens |
|------|--------------|
| **Find** | Searches several postcodes and keywords with a real browser (Playwright), opens every new ad and reads the full text |
| **Filter** | Skips ads that need a forklift/crane/truck licence, your own car, a training or degree, or a high German level |
| **Detect** | Finds the contact address, ads that say "apply on our website", and ads that mention a class B licence |
| **Match** | Chooses the CV profile (kitchen, cleaning, delivery, general ...) that fits the job title |
| **Prepare** | Writes a German application email with the right paragraph and attaches the right CV |
| **Report** | Shows statistics, for example how many ads mention a class B licence |

```
 AMS portal ──► scraper ──► filters ──► cv_picker ──► emailer (preview by default)
   (ads)       (Playwright)  (rules)    (profile)       │
                                                        └──► data/applications.csv (memory)
```

## Safety by design

- **Preview first.** `apply` only prints what it would send. You must add `--send` **and** set `enabled = true`.
- **Small limits.** Default: 10 emails per day, 20-40 seconds pause between emails.
- **Broken-CV protection.** Every CV is checked (real PDF, not empty) before the first email goes out.
- **No double emails.** The same address gets another email only after 14 days, and never more than 3 in total.
- **No secrets in files.** The email password is read from an environment variable. `config.toml`, CVs and data
  are ignored by git.

## Quick start

```bash
git clone https://github.com/YOUR-USERNAME/ams-job-assistant.git
cd ams-job-assistant
python3 -m venv venv && source venv/bin/activate
pip install -e ".[dev]"
python3 -m playwright install chromium

cp config.example.toml config.toml      # then fill in your details
# put your CV PDFs into cv/ (see config.toml)

ams-assistant find                      # search the portal, evaluate new ads
ams-assistant report                    # statistics
ams-assistant apply                     # PREVIEW of the applications (sends nothing)
```

To really send (optional, at your own responsibility):

```bash
export AMS_ASSISTANT_PASSWORD="your gmail app password"
# set enabled = true in the [send] section of config.toml
ams-assistant apply --send
```

Example output of `ams-assistant apply` (fake data):

```
2 applications are ready (daily limit 10, 0 already sent today).

  hr@example-firma.at                      Reinigungskraft (m/w/d)  -> CV profile 'cleaning'
  jobs@example-logistik.at                 Warenzusteller/in  -> CV profile 'delivery'

PREVIEW ONLY: nothing was sent. Add --send to send these emails.
```

## Project structure

```
src/ams_assistant/
  scraper.py    reads the portal (Playwright)
  filters.py    all rules: licence, exclusions, own car, contact address, online applications
  cv_picker.py  title -> CV profile
  emailer.py    builds emails, checks the CV, sends with limits
  storage.py    small CSV files as memory
  pipeline.py   find / prepare workflows
  cli.py        command line
tests/          27 tests (pytest)
templates/      email template (German)
docs/           how it works, responsible use
```

## Tests

```bash
pytest
```

The tests cover the filter rules (also tricky cases like "Krankenhaus" is not a crane), the address rules,
the email text, the broken-CV protection and the sending path with a fake mail server.

## Limitations (honest)

- The scraper depends on the current markup of the AMS site and may need a fix if the site changes.
- The rules are German text patterns. They are good heuristics, not perfect: always read an ad before you rely on it.
- Tested on my own searches in Carinthia, not at large scale.
- Only German job ads and German emails so far.

## Responsible use

This is for **personal job searching**. Respect the terms of the website you read, keep the request rate low,
do not send mass emails, and never publish other people's data (company contacts, email addresses).
See [docs/RESPONSIBLE_USE.md](docs/RESPONSIBLE_USE.md).

## Built with AI assistance

I built this project together with an AI assistant (Claude). I defined the problem, tested every version on the real
portal, reported the errors, decided the rules and fixed the problems that came up (wrong folders, empty
attachments, double emails). The AI wrote much of the code. I am working through the code module by module to understand it fully;
[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) is my explanation of how it works.

## Roadmap

- [ ] Job-market analysis (which skills and language levels do ads ask for?) with charts
- [ ] Settings for other countries / portals
- [ ] A reply tracker for the inbox
- [ ] English version of the email template

## License

MIT, see [LICENSE](LICENSE).
