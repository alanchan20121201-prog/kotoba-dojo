"""單一實例保護。

同時開兩個視窗時，兩邊都會寫 data/progress.json，後寫的會蓋掉先寫的。
用 Windows 具名 mutex 擋掉第二個實例；行程結束時 mutex 自動釋放，不會留下殘檔。
"""

from __future__ import annotations

import ctypes

MUTEX_NAME = "Local\\KotobaDojo.SingleInstance"
WINDOW_TITLE = "Kotoba Dojo — ことば道場"
ERROR_ALREADY_EXISTS = 183

_handle = None


def acquire() -> bool:
    """回傳 True 代表這是第一個實例。"""
    global _handle
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
        if not handle:
            return True  # 建立失敗就不要擋使用者
        _handle = handle
        return kernel32.GetLastError() != ERROR_ALREADY_EXISTS
    except Exception:
        return True


def focus_existing() -> bool:
    """把已經開著的視窗叫回前台。"""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, WINDOW_TITLE)
        if not hwnd:
            return False
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
        return True
    except Exception:
        return False
