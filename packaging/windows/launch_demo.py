"""Windowed executable entry point with a per-user diagnostic log."""
import ctypes
import os
import sys
import traceback
from pathlib import Path


def launch():
    directory = Path(os.environ.get('LOCALAPPDATA', str(Path.home() / 'AppData' / 'Local'))) / 'MercenaryDiary'
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'runtime.log').open('a', encoding='utf-8', buffering=1) as stream:
        sys.stdout = sys.stderr = stream
        try:
            from main import main
            main()
        except Exception:
            traceback.print_exc()
            ctypes.windll.user32.MessageBoxW(None,
                f'게임을 실행하는 중 오류가 발생했습니다.\n오류 기록: {directory / "runtime.log"}',
                '용병 일기', 0x10)
            raise SystemExit(1)


if __name__ == '__main__':
    launch()
