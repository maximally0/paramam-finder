"""Portable build. No code signing identity or publishing credentials needed."""
import sys
from pathlib import Path
import subprocess

name='Paramam Finder'
args=[sys.executable,'-m','PyInstaller','--noconfirm','--windowed','--onedir','--name',name,
      '--collect-all','ddgs','--collect-all','primp','--add-data','ui:ui','--exclude-module','duckdb',
      '--hidden-import','webview','--hidden-import','defusedxml.ElementTree']
if sys.platform=='darwin':
    args+=['--osx-bundle-identifier','works.paramam.finder.preview']
    if Path('ui/brand.icns').exists():args+=['--icon','ui/brand.icns']
else:
    args+=['--hidden-import','webview.platforms.edgechromium','--hidden-import','webview.platforms.win32']
if Path('india.sqlite').exists() and '--without-data' not in sys.argv:
    args+=['--add-data','india.sqlite:.']
subprocess.run(args+['app.py'],check=True)
