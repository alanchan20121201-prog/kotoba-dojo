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
    root.geometry("1100x1000")
    root.minsize(880, 780)
    root.configure(bg="#f4f5f7")
    # tk 在 Windows DPI-aware 下預設 scaling=fpixels/72（本機 1.668），
    # 會把字型與控制項放大 1.67 倍導致裁切；固定為 1.0 讓版面可預期。
    try:
        root.tk.call("tk", "scaling", 1.0)
    except Exception:
        pass

    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
