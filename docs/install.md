[← Finder](../README.md) / Installation

# Install Finder

[Get the release ZIP for your platform](https://github.com/maximally0/paramam-finder/releases/tag/v0.4.1). Extract everything into a new folder before opening it. The packages include the Maps engine. Allow the first browser search several minutes for Chromium setup. The optional India data file is separate. Place a compatible india.sqlite beside the executable or Mac app and restart.

## Windows quick start

1. Close any running Finder app. [Download the portable ZIP for Windows x64](https://github.com/maximally0/paramam-finder/releases/download/v0.4.1/Paramam-Finder-Windows-Portable.zip).
2. Right-click the ZIP, select **Extract All** and open the extracted **Finder** folder.
3. Double-click **Start-Finder.bat**. Leave the console open while using Finder. No system Python or WebView2 installation is required.
4. If no tab appears, paste the printed local address into Chrome or Edge. Press Enter in the console to reopen the tab. The address changes on restart.
5. Export Excel through the browser. Pause the queue before typing **Q** and pressing Enter in the console to quit.

The Windows versions share the saved queue for the current Windows account. Keep the optional india.sqlite next to the batch file. If the launcher reports missing files, extract the entire archive again to a short path. If Windows blocks a file, check the download source and checksum and keep security protections enabled.

## Build from source instead

Use Git and [Python 3.12](https://www.python.org/downloads/). The commands use a project-specific environment. No activation, cloud server or database account is required. The old v0.1.x ZIP is a different build.

## macOS

**ZIP install** — Apple silicon only. Extract and open Paramam Finder.app. The build is ad hoc signed but not Apple-notarized. The steps below are for developers.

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

Run app.py with --browser for the portable interface. The native window requires WebView2.

Use 64-bit Python 3.12, Git and [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/). Run in PowerShell. Windows CI checks the packaged application and a synthetic Chromium page. Live Maps results depend on network and provider access.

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
