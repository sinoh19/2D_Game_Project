"""Resolve SDL before pico2d imports it; do not depend on the working directory."""
import os
import sys
from pathlib import Path

root = Path(sys._MEIPASS)
dlls = root / 'sdl2dll' / 'dll'
os.environ['PYSDL2_DLL_PATH'] = str(dlls)
os.environ['PICO2D_DATA_PATH'] = str(root / 'pico2d' / 'data')
if hasattr(os, 'add_dll_directory'):
    _dll_directory = os.add_dll_directory(str(dlls))
