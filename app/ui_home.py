"""首頁：級別切換、每日統計、練習入口。"""

from __future__ import annotations

import tkinter as tk
from typing import TYPE_CHECKING

from . import stats
from .ruby import zh_family
from .theme import ACCENT, ACCENT_DARK, BG, INK, LINE, MUTED, OK_FG

if TYPE_CHECKING:
    from .ui import App


class HomeMixin:
    def _build_home(self) -> None:  # type: ignore[name-defined]
        self: "App"
        self.home = tk.Frame(self.root, bg=BG)
        box = tk.Frame(self.home, bg=BG)
        # 固定內容寬度並置中：打包版在 Windows DPI 縮放下，
        # fill="x"/relwidth 會讓內容溢出可見範圍，固定寬度最穩定。
        box.place(relx=0.5, rely=0.5, anchor="center", width=660)

        top = tk.Frame(box, bg=BG)
        top.pack(fill="x")
        self.level_button_parent = top
        tk.Label(
            top, text="ことば道場", font=(zh_family(), 30, "bold"), bg=BG, fg=INK
        ).pack(side="left")

        self.level_buttons = {}
        for level in reversed(self.levels):
            button = tk.Button(
                top, text=level["name"], font=(zh_family(), 11),
                bg=BG, fg=MUTED, activebackground=BG, activeforeground=INK,
                relief="flat", bd=0, padx=10, pady=4, cursor="hand2", takefocus=0,
                highlightthickness=0,
                command=lambda lid=level["id"]: self.switch_level(lid),
            )
            button.pack(side="right", padx=(2, 0))
            self.level_buttons[level["id"]] = button
        self._paint_levels()

        self.home_sub = tk.Label(box, text="", font=(zh_family(), 11), bg=BG, fg=MUTED)
        self.home_sub.pack(anchor="w", pady=(6, 0))

        stats_row = tk.Frame(box, bg=BG)
        stats_row.pack(fill="x", pady=(26, 0))
        for i, attr in enumerate(("home_today", "home_streak", "home_due")):
            stats_row.columnconfigure(i, weight=1, uniform="stat")
            cell = tk.Frame(stats_row, bg=BG)
            cell.grid(row=0, column=i, sticky="w")
            value = tk.Label(cell, text="–", font=(zh_family(), 34, "bold"), bg=BG, fg=INK)
            value.pack(anchor="w")
            caption = tk.Label(cell, text="", font=(zh_family(), 10), bg=BG, fg=MUTED)
            caption.pack(anchor="w")
            setattr(self, attr, value)
            setattr(self, attr + "_cap", caption)

        self.home_today.bind("<Button-1>", self.cycle_goal)
        self.home_today_cap.bind("<Button-1>", self.cycle_goal)

        self.home_primary = tk.Button(
            box, text="開始練習", font=(zh_family(), 14, "bold"),
            bg=ACCENT, fg="white", activebackground=ACCENT_DARK, activeforeground="white",
            relief="flat", bd=0, pady=14, cursor="hand2", takefocus=0,
            command=self._start_primary,
        )
        self.home_primary.pack(fill="x", pady=(26, 0))

        links = tk.Frame(box, bg=BG)
        links.pack(fill="x", pady=(18, 0))

        def link(parent, text, command):
            return tk.Button(
                parent, text=text, font=(zh_family(), 10), bg=BG, fg=MUTED,
                activebackground=BG, activeforeground=INK, relief="flat", bd=0,
                padx=2, pady=2, cursor="hand2", takefocus=0, highlightthickness=0,
                command=command,
            )

        secondary = (
            ("隨機練習", "mixed"), ("日 → 中", "jp2zh"), ("中 → 日", "zh2jp"),
            ("打字", "typing"), ("例句挖空", "cloze"), ("聽寫", "dictation"),
        )
        for i, (text, mode) in enumerate(secondary):
            if i:
                tk.Label(links, text="·", font=(zh_family(), 10), bg=BG, fg=LINE).pack(
                    side="left", padx=4
                )
            link(links, text, lambda m=mode: self.start_mode(m)).pack(side="left")

        # 次要入口分兩列，窄視窗也不會被切掉
        extra = tk.Frame(box, bg=BG)
        extra.pack(fill="x", pady=(6, 0))
        self.home_wrong_link = link(extra, "錯題", lambda: self.start_mode("wrong"))
        self.home_wrong_link.pack(side="left")
        tk.Label(extra, text="·", font=(zh_family(), 10), bg=BG, fg=LINE).pack(
            side="left", padx=4
        )
        self.home_auto_link = link(extra, "自動朗讀：開", self.toggle_auto_read)
        self.home_auto_link.pack(side="left")

        tk.Button(
            box, text="單字簿　搜尋、篩選全部單字 →", font=(zh_family(), 10),
            bg=BG, fg=MUTED, activebackground=BG, activeforeground=INK,
            relief="flat", bd=0, pady=4, cursor="hand2", takefocus=0,
            highlightthickness=0, anchor="w", command=self.show_wordbook,
        ).pack(fill="x", pady=(16, 0))

        tk.Button(
            box, text="資料：匯入詞表 · 備份 · 還原 →", font=(zh_family(), 10),
            bg=BG, fg=MUTED, activebackground=BG, activeforeground=INK,
            relief="flat", bd=0, pady=4, cursor="hand2", takefocus=0,
            highlightthickness=0, anchor="w", command=self.open_data_menu,
        ).pack(fill="x", pady=(2, 0))

    def _update_level_texts(self) -> None:
        name = self.level["name"]
        count = len(self.words)
        self.level_badge.configure(text=f"{name} 單字")
        self.home_sub.configure(text=f"{name} 單字 · {count} 詞 · 漢字上方標假名")
        self.home_auto_link.configure(
            text="自動朗讀：開" if self.prog.get("auto_read") else "自動朗讀：關"
        )

    def toggle_auto_read(self) -> None:
        self.prog["auto_read"] = not bool(self.prog.get("auto_read"))
        self._mark_dirty()
        self._update_level_texts()
        self._update_auto_button()

    def show_home(self) -> None:
        self._flush_progress()
        self._update_level_texts()
        today = stats.today_count(self.prog)
        goal = stats.goal(self.prog)
        due = len(self._review_ids())
        wrong = len(self.prog.get("wrong", []))
        reached = today >= goal
        self.home_today.configure(text=str(today), fg=OK_FG if reached else INK)
        self.home_today_cap.configure(
            text=f"今日 · 目標 {goal}" + ("　已達成" if reached else "")
        )
        self.home_streak.configure(text=str(stats.streak(self.prog)))
        self.home_streak_cap.configure(text="連續天數")
        self.home_due.configure(text=str(due), fg=ACCENT if due else INK)
        self.home_due_cap.configure(text="待複習")
        self.home_wrong_link.configure(text=f"錯題 {wrong}" if wrong else "錯題")
        self.home_primary.configure(text=f"開始複習（{due}）" if due else "開始練習")
        if hasattr(self, "book"):
            self.book.place_forget()
        self._page = "home"
        if self._search_job is not None:
            self.root.after_cancel(self._search_job)
            self._search_job = None
        self.home.place(x=0, y=0, relwidth=1, relheight=1)
        self.home.lift()

    def _start_primary(self) -> None:
        self.start_mode("review" if self._review_ids() else "mixed")

    def start_mode(self, mode: str) -> None:
        self._flush_progress()
        self._page = "quiz"
        if self._search_job is not None:
            self.root.after_cancel(self._search_job)
            self._search_job = None
        self.home.place_forget()
        if hasattr(self, "book"):
            self.book.place_forget()
        self.mode = mode
        self._paint_modes()
        self.next_question()
