"""Fetch the pinned upstream Maps executable and its browser runtime."""
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

RELEASE='v1.33.0'
PACKAGES={
    ('darwin','arm64'):('darwin-arm64','06112b43303c1ae88f1d065eb7263346ce7e0cd00efec8e727bb4d73a1deb0db'),
    ('darwin','x86_64'):('darwin-amd64','0ce3614863e1ecba66e15fe6d1be8c7df4bed607e40b2996f2f90ed2df8b8444'),
    ('win32','amd64'):('windows-amd64.exe','7f7d229edb466451a5693b521f42febb24d4c25d184eda279a5bdff14ab0ba8a')
}
def install():
    key=(sys.platform,platform.machine().lower())
    if key not in PACKAGES:raise SystemExit('Use macOS or 64-bit Windows with x64 Python.')
    target,digest=PACKAGES[key]
    folder=Path(__file__).resolve().parent/'private-maps'
    folder.mkdir(exist_ok=True)
    binary=folder/('maps-engine.exe' if sys.platform=='win32' else 'maps-engine')
    def verified(p):return p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==digest
    if not verified(binary):
        link=f'https://github.com/gosom/google-maps-scraper/releases/download/{RELEASE}/google_maps_scraper-{RELEASE[1:]}-{target}'
        temp=folder/'download.part'
        print('Downloading',link,flush=True)
        with urllib.request.urlopen(link,timeout=90) as src,temp.open('wb') as out:
            shutil.copyfileobj(src,out)
        if not verified(temp):raise SystemExit('Checksum mismatch. No executable installed.')
        temp.chmod(0o755)
        temp.replace(binary)
    print('Checksum verified. Setting up Chromium…',flush=True)
    subprocess.run([str(binary)],env={**os.environ,'DISABLE_TELEMETRY':'1','PLAYWRIGHT_INSTALL_ONLY':'1'},check=True)
if __name__=='__main__':install()
