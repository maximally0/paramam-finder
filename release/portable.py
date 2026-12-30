"""Build a self-contained browser edition from the Windows CI interpreter."""
from pathlib import Path
import shutil
import subprocess
import sys

root = Path('dist/Finder')
runtime = root / 'runtime'
runtime.mkdir(parents=True)
base = Path(sys.base_prefix)
for pattern in ('python.exe', '*.dll', 'LICENSE.txt'):
    for src in base.glob(pattern):
        shutil.copy2(src, runtime)
for name in ('DLLs', 'Lib'):
    shutil.copytree(base/name, runtime/name, ignore=shutil.ignore_patterns(
        'site-packages', '__pycache__', 'test', 'tests', 'ensurepip', 'idlelib', 'tkinter'))
(runtime/'python312._pth').write_text('Lib\nDLLs\nLib/site-packages\n.\n..\nimport site\n')
deps = [line for line in Path('requirements.txt').read_text().splitlines()
        if line and not line.startswith(('pyinstaller', 'pywebview'))]
subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-compile',
                '--target', str(runtime/'Lib/site-packages'), *deps], check=True)
for name in ('app.py','finder.py','importer.py','jobs.py','maps_source.py','maps_card.cjs',
             'sheets.py','private-maps/maps-engine.exe','release/GOSOM-LICENSE.txt'):
    shutil.copy2(name, root)
(root/'ui').mkdir()
for name in ('index.html','app.js','style.css'):
    shutil.copy2(Path('ui')/name,root/'ui')
for name in ('Start-Finder.bat','WINDOWS.txt'):
    (root/name).write_bytes(Path('release',name).read_text().replace('\n','\r\n').encode())
shutil.make_archive('Paramam-Finder-Windows-Portable','zip','dist','Finder')
