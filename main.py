"""Kotoba Dojo — 日語 N5 單字雙選題練習器。"""

import ctypes
import tkinter as tk
from tkinter import messagebox

from app.single import acquire, focus_existing
from app.ui import App


def enable_dpi_awareness() -> None:
    """讓 tkinter 在高 DPI 縮放下不發虛。"""
    for call in (
        lambda: ctypes.windll.shcore.SetProcessDpiAwareness(1),
        lambda: ctypes.windll.user32.SetProcessDPIAware(),
    ):
        try:
            call()
            return
        except Exception:
            continue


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
    root.geometry("820x700")
    root.minsize(720, 660)
    root.configure(bg="#f4f5f7")
    try:
        root.tk.call("tk", "scaling", root.winfo_fpixels("1i") / 72.0)
    except Exception:
        pass
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
