"""Kotoba Dojo — 日語單字練習器。"""

import ctypes
import tkinter as tk
from tkinter import messagebox

from app.single import acquire, focus_existing
from app.ui import App


def enable_dpi_awareness() -> None:
    """讓 tkinter 在高 DPI 縮放下不發虛；打包版另由 app.manifest 宣告。"""
    try:
        # 回傳值是 HRESULT，失敗時不會拋例外，必須明確檢查
        if ctypes.windll.shcore.SetProcessDpiAwareness(2) >= 0:
            return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def main() -> None:
    enable_dpi_awareness()

    if not acquire():
        # 已經有一個實例在跑：把它的視窗叫回前台，避免兩邊同時寫進度檔
        if not focus_existing():
            root = tk.Tk()
            root.withdraw()
            messagebox.showinfo("Kotoba Dojo", "程式已經在執行中。")
            root.destroy()
        return

    root = tk.Tk()
    root.title("Kotoba Dojo — ことば道場")
    root.geometry("1200x1280")
    root.minsize(1000, 1000)
    root.configure(bg="#f4f5f7")
    # 保留 tk 原生 DPI scaling（本機 1.668）讓字型夠大；
    # 視窗尺寸在 _fit_window 依內容需求設定，避免裁切。

    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
