![Paramam Finder — business names in, phone leads out](docs/finder.svg)

<div align="center">

[![Desktop checks](https://github.com/maximally0/paramam-finder/actions/workflows/windows.yml/badge.svg?branch=main)](https://github.com/maximally0/paramam-finder/actions/workflows/windows.yml)
![Preview](https://img.shields.io/badge/portable-0.4.1-2268ED)
![Python](https://img.shields.io/badge/Python-3.12-142746)
![Formats](https://img.shields.io/badge/import-CSV_%2B_XLSX-167556)

**[Install on Mac](docs/install.md#macos) · [Install on Windows](docs/install.md#windows-quick-start) · [Sample CSV](examples/sample.csv) · [How it works](docs/guide.md)**

</div>

# From a messy spreadsheet to a call list

Finder is a desktop app for looking up Indian businesses. Paste one name or drop in several spreadsheets. Check which columns Finder recognized, start the queue, then review phone numbers alongside their listings and export an Excel workbook.

The original use case was simple. My father had a long list of businesses and a lot of manual searching ahead of him. The names were there. The phone numbers weren’t.

> **[Download Windows x64 · BAT launcher](https://github.com/maximally0/paramam-finder/releases/download/v0.4.1/Paramam-Finder-Windows-Portable.zip)** · **[Download Mac (Apple silicon)](https://github.com/maximally0/paramam-finder/releases/download/v0.4.0/Paramam-Finder-0.4.0-macOS-arm64.zip)** · [Release notes and checksums](https://github.com/maximally0/paramam-finder/releases/tag/v0.4.1)
>
> Extract the entire ZIP. On Windows double-click **Start-Finder.bat** and keep the console open. On Mac open **Paramam Finder.app**. The first browser lookup downloads Chromium. No Python or paid API key is required for these downloads. External search availability varies.

![Finder processing six fictional businesses with the phone inspector open](docs/workspace.png)

*The screenshots use synthetic records. A phone candidate is a suggestion to review, never a guarantee of ownership or reachability.*

Need a research workflow built around your sales team? [Talk to Paramam Works ↗](https://paramam.works/contact/?service=finder&utm_source=github&utm_medium=referral&utm_campaign=finder)

## A typical run

| Step | What you do | What Finder does |
| --- | --- | --- |
| **01 · Import** | Paste a row or select several files together. | Looks for company names, GSTINs, cities, states, websites and mobiles, even under inconsistent headings. |
| **02 · Check** | Review a few examples from each file. | Lets you correct the sheet, row range and column assignments before searching. |
| **03 · Run** | Choose a source and pace. Keep the computer awake. | Skips exact duplicates, works through one shared queue and saves each outcome locally. |
| **04 · Review** | Check the source, accept or reject a suggestion, or enter a number by hand. | Prioritizes mobiles, keeps other listed phones and flags possible out-of-area branches. |
| **05 · Export** | Click **Export Excel**, even mid-run. | Includes mapped fields, phone candidates, alternate branches, source links, status and lookup notes. |

<details>
<summary><strong>See the file mapping screen</strong></summary>

![A multi-file import with field assignments and pacing controls](docs/import.png)

</details>

## Leave the queue running

| Online pace | Starts per hour at most | 1,000 online companies | 2,000 online companies |
| --- | ---: | ---: | ---: |
| **60 seconds** · default | 60 | ~16 h 40 min | ~33 h 20 min |
| **30 seconds** | 120 | ~8 h 20 min | ~16 h 40 min |

These are pacing estimates. Cached or supplied contacts may finish sooner. Long searches, sleep and verification prompts can take longer. The timer separates **company starts**, not individual HTTP requests. A company lookup may check multiple pages. The app remembers the last start across restarts. Reopen and choose **Resume** to continue.

## Choose your source

- **Google Maps** uses [gosom/google-maps-scraper](https://github.com/gosom/google-maps-scraper) and a Chromium place-card reader. The packaged app handles [browser setup](docs/install.md#maps-runtime) on first use.
- **Web fallback** is a separate mode for business websites and public search via DDGS. You can switch modes when rechecking a row.
- **Local only** uses supplied mobiles, previously accepted contacts and an optional local directory. The large India directory is not included in this repository.

Only use sources that permit your intended use. [Google Maps’ terms](https://www.google.com/help/terms_maps/) prohibit mass downloads and bulk feeds. Pacing does not grant permission or prevent restrictions. For large files, use authorized data. Finder pauses for detected blocks and never solves CAPTCHAs.

## Under the hood

| Component | Responsibility |
| --- | --- |
| [Importer](importer.py) · [openpyxl](https://openpyxl.readthedocs.io/) | Column inference, spreadsheet previews and Excel output |
| [Queue](jobs.py) · SQLite | Durable work, rate limits, pause and restart |
| [Maps adapter](maps_source.py) · [place cards](maps_card.cjs) | Listing search, browser reading and branch selection |
| [Lookup logic](finder.py) · [phonenumbers](https://github.com/daviddrysdale/python-phonenumbers) | Website checks, normalized matching and Indian mobile classification |
| [Desktop shell](app.py) · [pywebview](https://pywebview.flowrl.com/) | Native window and a loopback-only local server |

**[Read the operator guide](docs/guide.md)** · **[Run the tests](docs/install.md#testing)** · **[Report a problem](https://github.com/maximally0/paramam-finder/issues)**

Please use fictional rows in issue reports. Keep customer workbooks, contact exports and database files private.

---

Built by **Paramam** · [Share image](docs/social.png)
