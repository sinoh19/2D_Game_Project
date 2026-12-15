"""Build and archive the Windows demo. Does not launch the game or run tests."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    if sys.platform != 'win32':
        raise SystemExit('Windows x64 Python에서 실행하세요.')
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                    '--workpath', str(ROOT / 'build/windows'),
                    '--distpath', str(ROOT / 'dist/windows'),
                    str(ROOT / 'packaging/windows/MercenaryDiary.spec')], cwd=ROOT, check=True)
    folder = ROOT / 'dist/windows/MercenaryDiary'
    shutil.copy2(ROOT / 'packaging/windows/플레이 안내.txt', folder / '플레이 안내.txt')
    licenses = folder / 'third-party-licenses'
    for package in ('pico2d', 'PySDL2', 'pysdl2-dll', 'pyinstaller'):
        dist = importlib.metadata.distribution(package)
        for entry in dist.files or ():
            if any(word in str(entry).lower() for word in ('license', 'copying')):
                source = Path(dist.locate_file(entry))
                if source.is_file():
                    target = licenses / package / Path(str(entry)).name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target)
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    (folder / 'build-info.json').write_text(json.dumps({
        'source_commit': revision, 'platform': 'Windows x64', 'python': sys.version,
        'pyinstaller': importlib.metadata.version('pyinstaller'),
        'save_directory': '%LOCALAPPDATA%\\MercenaryDiary',
        'runtime_tests_executed': False,
        'debug_ui_enabled': False,
    }, ensure_ascii=False, indent=2), encoding='utf-8')
    archive = Path(shutil.make_archive(str(ROOT / 'dist/MercenaryDiary-Windows-x64'),
                                      'zip', folder.parent, folder.name))
    digest = hashlib.file_digest(archive.open('rb'), 'sha256').hexdigest()
    archive.with_suffix('.zip.sha256').write_text(f'{digest}  {archive.name}\n', encoding='ascii')
    print(f'Archive: {archive}\nSize: {archive.stat().st_size:,} bytes\nSHA256: {digest}')


if __name__ == '__main__':
    main()
