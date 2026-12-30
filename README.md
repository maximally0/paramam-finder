# Finder by Paramam • desktop preview

This development branch does not publish releases. The Windows workflow builds and tests a WebView2 window on a hosted runner. The local Mac preview uses WKWebView. Use a single copy at a time. The test database and real preview database are separate.

## Try it

- Type a business name and city or import a CSV / XLSX. Review the detected columns and range before import. Fields can be reassigned. A GSTIN prefix may suggest a state. This is a pattern check, not government registration verification.
- Lookup order is an existing mobile on the row, a previously accepted number for the same GSTIN and normalized name, the optional local directory, then optional website checks, Yahoo and DuckDuckGo. A name match cannot establish ownership. A partial result may have only a website, address or email. Do not treat a candidate as an accepted lead.
- Enable web fallback for new rows or search gaps after an offline pass. This sends names and locations to external search providers and visits candidate websites. Domain names can be inferred from distinctive company names. Check source terms and only search data you are allowed to use. External sites can be slow, inaccessible or wrong.
- Use Browser to open a search in the default browser, complete any verification yourself, then enter the number and source. Browser cookies never need to be shared with the app. Check again can take a company website instead.
- The queue pauses on a provider block or three consecutive unavailable results. Reopening restores interrupted rows to the paused queue. Resuming starts the pending rows. Retry unavailable rechecks failed rows. An active lookup has a 32-second worker deadline.
- Export includes all saved rows, including unfinished rows and unverified suggestions. Only supported mapped fields are kept. The database is local, unencrypted and separate from 0.1.x. On macOS it lives under ~/Library/Application Support/ParamamFinder/Preview. On Windows use %LOCALAPPDATA%/ParamamFinder/Preview.

## Development

Python 3.12, pip install -r requirements.txt, then python app.py. Run python -m unittest discover -s tests -v. Build with python build_desktop.py. The packaged --test mode uses temporary data and writes passed.txt in the current directory after the window renders a synthetic company. Test mode does not query live providers.

The optional india.sqlite index is excluded from source control and automatically included when present during packaging. Without it, use the website fallback or a spreadsheet containing phone numbers. The Mac preview uses a filtered Overture Maps Foundation Places extract from 2026-12-16.0, restricted to sources tagged only CDLA-Permissive-2.0. See ui/assets/CDLA-Permissive-2.0.txt and https://docs.overturemaps.org/attribution/#places. Only a subset of Indian places with phone or website data is included. The database is not a GST registry.

Brand artwork belongs to Paramam. Font, icon and directory terms are under ui/assets.
The source-only preview runs with system fonts. Local brand assets, licensed artwork, and the offline index are not part of this branch.
