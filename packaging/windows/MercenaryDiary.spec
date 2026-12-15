# PyInstaller one-folder distribution; assets stay at their original relative paths.
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules, copy_metadata

root = Path(SPECPATH).resolve().parents[1]
datas = [(str(root / name), name) for name in ('assets', 'maps', 'data')]
datas += collect_data_files('pico2d')
for package in ('pico2d', 'PySDL2', 'pysdl2-dll'):
    datas += copy_metadata(package)
binaries = collect_dynamic_libs('sdl2dll')
binaries += [(str(root / 'game/native/smooth_music_win64.dll'), 'game/native')]
a = Analysis([str(root / 'packaging/windows/launch_demo.py')],
             pathex=[str(root)], binaries=binaries, datas=datas,
             hiddenimports=collect_submodules('game') + collect_submodules(
                 'sdl2', filter=lambda name: not name.startswith(('sdl2.test', 'sdl2.examples'))) + ['sdl2dll'],
             hookspath=[], hooksconfig={},
             runtime_hooks=[str(root / 'packaging/windows/runtime_hook.py')],
             excludes=['pip', 'setuptools', 'pytest', 'tkinter'], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='MercenaryDiary',
          debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
          console=False, disable_windowed_traceback=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='MercenaryDiary')
