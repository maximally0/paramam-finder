[← Finder](../README.md) / Operator guide

# Import, run and review

## Prepare the queue

Paste a single name or tab-separated row in **Find a business**. Multiple pasted lines open the importer. For files, use **Import list** or drag in up to 40 CSV or XLSX files together. Keep each file below 25 MB and each worksheet below 20,000 rows and 350 columns.

Finder scores headings and example values. GSTIN-like strings, mobile patterns, company suffixes and place names are clues. It can suggest a state from the first two GSTIN digits. This is not GST registration verification. It does not call an AI service.

Use the file selector to inspect each file. Choose one visible sheet per file, the first and last data rows, and an assignment for each recognized column. **Ignore** excludes a field. Review the skipped count. Financial summaries, merged cells, formulas without stored values and multiple tables can require cleanup. Only mapped fields survive export, so keep the originals.

![Import settings with two fictional workbooks](import.png)

## Set the pace

The file selection shares one source choice and one online timer. Imports join the same persistent queue. Exact duplicate keys use company, city, state, GSTIN and website. If you want to update an existing row use **Check again** instead of reimporting it.

- **60 seconds** is the default minimum time between the starts of two online companies. **30 seconds** is the other option. A search taking longer than its interval delays the next row. There is only one active company at a time.
- The countdown appears beside the progress bar. Changing the interval applies to the queue, including later files. A slow or suspended computer will not start multiple catch-up searches at once.
- Keep Finder open and the computer awake. You can minimize the window. Closing the app saves unfinished work. Reopen it and press **Resume**.
- The app can pause for a detected block or three consecutive unavailable results. A rate limit is not a guarantee against provider restrictions. An individual company can involve more than one network request.

## How a row is resolved

1. A mobile already supplied in the sheet can go straight to review. A previously accepted number for the same GSTIN and normalized business name can also be suggested.
2. In Maps mode the app looks for the business around its stated location. A fast lookup is available for supported city centers. Other searches use the browser. A separate place-card reader handles single results. A name-only retry can find another branch when the first search fails. If no business matches, Finder can check an installed local index.
3. In local mode Finder checks the optional SQLite directory. Web fallback can then visit supplied or inferred websites, check contact pages and use Yahoo or DuckDuckGo through [DDGS](https://github.com/deedy5/ddgs). Web fallback and Maps are separate choices.
4. Matching favors mobiles and keeps other listed phones. City is a preference. Check the source before calling, especially when a company name is common. Indian number formatting does not establish ownership or WhatsApp availability.

### Local data

[Directory builder](../directory.py) is a developer utility for prepared Parquet inputs, not a download of a national contact list. It requires DuckDB separately. The local preview used a filtered [Overture Places](https://docs.overturemaps.org/guides/places/) snapshot. To use your own compatible data, provide columns `org, city, region, street, pin, tel, site, id, licenses`, where licenses is a string list. The builder selects rows with only the CDLA-Permissive-2.0 license. Run `python directory.py input.parquet` from the project root with the environment active. Observe source licensing and attribution. The app reads `india.sqlite` beside the Python source.

## What each status means

| Status | Meaning |
| --- | --- |
| Queued | Waiting for a turn, timer or manual resume |
| Searching | The active row |
| Review | A contact suggestion, including possible alternate branches |
| Accepted | You approved the number |
| Partial | Some useful details, no confirmed candidate |
| No match | No suitable business match from the chosen route |
| Unavailable | A provider, browser or connection failed. Check the source log before retrying |
| Rejected | You discarded the suggested phone |

**Browser** opens a manual search. Sign-in or verification stays in your browser. Paste the number and a public source link into Finder. A browser verification does not automatically transfer to the separate background process.

## Privacy and reuse

The queue is a local, unencrypted SQLite database in `~/Library/Application Support/ParamamFinder/QueuePreview` on Mac and `%LOCALAPPDATA%\ParamamFinder\QueuePreview` on Windows. It is separate from earlier previews. Export before clearing the workspace. The app does not automatically remove exported files.

Maps sends names and locations to Google. Web searches can send these fields to other providers and visit websites. Review the input preview to avoid sending misplaced private data. Use only data you are entitled to process, follow service terms and respect contact preferences. [Google Maps terms](https://www.google.com/help/terms_maps/) prohibit mass downloads and bulk feeds.

This repository is public. No project-wide reuse license has been granted here. Dependencies retain their own terms, including the [Maps scraper MIT license](https://github.com/gosom/google-maps-scraper/blob/v1.33.0/LICENSE) and [Playwright license](https://github.com/microsoft/playwright/blob/main/LICENSE). Check those terms before redistribution.
