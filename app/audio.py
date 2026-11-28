"""播放本機音檔並支援即時語速調整。

優先使用 Windows Media Player COM（可連續調速 0.5x–1.5x）；
沒有 pywin32 時退回 Windows MCI（正常速度）。
"""

from __future__ import annotations

import ctypes
import itertools
import threading
from pathlib import Path

_counter = itertools.count(1)
_wmp = None
_wmp_checked = False


def _mci() -> object | None:
    try:
        return ctypes.windll.winmm
    except (AttributeError, OSError):
        return None


def available() -> bool:
    return _mci() is not None or _wmp_player() is not None


def _wmp_player():
    """取得共用的 Windows Media Player 物件（單一實例，避免多開）。"""
    global _wmp, _wmp_checked
    if _wmp_checked:
        return _wmp
    _wmp_checked = True
    try:
        import win32com.client  # type: ignore

        _wmp = win32com.client.Dispatch("WMPlayer.OCX")
    except Exception:
        _wmp = None
    return _wmp


def wmp_available() -> bool:
    """是否能即時調速。"""
    return _wmp_player() is not None


def _play_mci(path: Path) -> bool:
    mci = _mci()
    if mci is None:
        return False
    alias = f"kd{next(_counter)}"

    def worker() -> None:
        try:
            if mci.mciSendStringW(f'open "{path}" alias {alias}', None, 0, None):
                return
            mci.mciSendStringW(f"play {alias} wait", None, 0, None)
        finally:
            mci.mciSendStringW(f"close {alias}", None, 0, None)

    threading.Thread(target=worker, daemon=True).start()
    return True


def _play_wmp(path: Path, rate: float) -> bool:
    player = _wmp_player()
    if player is None:
        return False

    def worker() -> None:
        try:
            player.settings.rate = rate
            player.URL = str(path)
            player.controls.play()
        except Exception:
            pass

    threading.Thread(target=worker, daemon=True).start()
    return True


def play(path: str | Path, rate: float = 1.0, slow: bool = False) -> bool:
    """播放音檔；rate 為 0.5–1.5 的語速倍率。"""
    target = Path(path)
    if not target.exists():
        return False
    if slow:
        rate = 0.5
    rate = max(0.5, min(1.5, float(rate)))

    if rate != 1.0 and wmp_available():
        return _play_wmp(target, rate)
    return _play_mci(target)
