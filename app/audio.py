"""用 Windows 內建的 MCI（winmm）播放本機音檔，不需要任何第三方套件。

支援 MP3 / WAV；每次播放用獨立 alias，播完自動 close，
所以連續點擊不會互相卡住。
"""

from __future__ import annotations

import ctypes
import itertools
import threading
from pathlib import Path

_counter = itertools.count(1)


def _mci() -> object | None:
    try:
        return ctypes.windll.winmm
    except (AttributeError, OSError):
        return None


def available() -> bool:
    return _mci() is not None


def play(path: str | Path) -> bool:
    """在背景執行緒播放，立即回傳是否成功送出指令。"""
    target = Path(path)
    if not target.exists():
        return False
    mci = _mci()
    if mci is None:
        return False

    alias = f"kd{next(_counter)}"

    def worker() -> None:
        try:
            if mci.mciSendStringW(f'open "{target}" alias {alias}', None, 0, None):
                return
            # wait：等播放結束才回來，避免 alias 被下一次播放關掉
            mci.mciSendStringW(f"play {alias} wait", None, 0, None)
        finally:
            mci.mciSendStringW(f"close {alias}", None, 0, None)

    threading.Thread(target=worker, daemon=True).start()
    return True
