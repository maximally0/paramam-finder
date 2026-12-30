[← Finder](../README.md) / Installation

# Run Finder from source

Use Git and [Python 3.12](https://www.python.org/downloads/). The commands use a project-specific environment. No activation, cloud server or database account is required. The old v0.1.x ZIP is a different build.

## macOS

Tested on Apple silicon. Intel has an upstream executable but has not been tested here. The app uses macOS WebKit.

```bash
git clone https://github.com/maximally0/paramam-finder.git
cd paramam-finder
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python setup_maps.py
.venv/bin/python app.py
```

## Windows

Use 64-bit Python 3.12, Git and [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/). Run in PowerShell. The hosted Windows check covers the native window and synthetic data. The full Maps runtime has been tested on Mac only.

```powershell
git clone https://github.com/maximally0/paramam-finder.git
Set-Location paramam-finder
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup_maps.py
.\.venv\Scripts\python.exe app.py
```

## Maps runtime

The optional [installer](../setup_maps.py) selects the matching [v1.33.0 release](https://github.com/gosom/google-maps-scraper/releases/tag/v1.33.0), checks its SHA-256 digest against a pinned value, and asks it to install Playwright and Chromium. Allow several hundred MB and a few minutes. Telemetry is disabled for these calls. Run this once per computer under the account that will run Finder. Rerun if the browser cache is removed. No Chrome extension or browser login is needed.

If skipping setup, disable Google Maps before starting a lookup. The source tree does not include the optional directory, so a name-only local search cannot discover new contacts without your own index. The public UI uses system fonts. Private branding files are not needed.

## First run

1. Open **Import list** and choose [sample.csv](../examples/sample.csv) from your checkout.
2. Review the three fictional businesses. Turn off both external options for this demonstration. Import the list and inspect the queue. Without a local directory, no match is expected.
3. Choose **Browser** for a row to record a known business contact manually, or try a permitted individual online lookup.
4. Export a workbook. Close and reopen Finder to verify that saved rows persist.

## Testing

Run from the project root. Substitute the Windows interpreter path from above on Windows.

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python app.py --test
```

The suite uses fixtures and simulated providers. The desktop check needs a graphical session and writes a confirmation to `passed.txt` after a temporary workspace renders a test row. It also checks HTTP responses, worker startup and Excel export. These checks do not establish search-provider uptime or contact accuracy.

## Build a desktop bundle

```bash
.venv/bin/python build_desktop.py --without-data
```

On Windows use `.\.venv\Scripts\python.exe build_desktop.py --without-data`. Look under `dist` for **Paramam Finder.app** on Mac or **Paramam Finder/Paramam Finder.exe** on Windows. Keep the Windows folder intact. Build separately on each OS. The executable uses the current user’s Playwright cache. Local builds are not notarized or publisher-signed.

## Troubleshooting

| Symptom | Next step |
| --- | --- |
| Maps runtime unavailable | Run the setup script again under the same user. Verify network access and free space. |
| Empty WebView on Windows | Check WebView2 and use the current branch. Run the desktop test from PowerShell. |
| File has the wrong columns | Choose the right file and sheet, adjust row limits and map the fields manually. |
| A queue is paused | Inspect Source checks. Finish manual verification in your browser, or wait until the provider permits access. |
| No hits in local mode | Check whether an index is installed. No customer database is bundled. |
| Updating | Export first, close Finder, run `git pull --ff-only`, then repeat the dependency installation and launch steps. |

[Operator guide →](guide.md)
