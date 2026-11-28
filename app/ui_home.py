"""首頁：級別切換、每日統計、練習入口。"""

from __future__ import annotations

import tkinter as tk
from typing import TYPE_CHECKING

from . import stats
from .ruby import zh_family
from .theme import ACCENT, ACCENT_DARK, BG, CARD, INK, LINE, MUTED, OK_FG

if TYPE_CHECKING:
    from .ui import App


class HomeMixin:
    def _build_home(self) -> None:  # type: ignore[name-defined]
        self: "App"
        self.home = tk.Frame(self.root, bg=BG)
        # 固定內容寬度置中；打包版 DPI 縮放最穩定，不會裁切
        box = tk.Frame(self.home, bg=BG)
        box.place(relx=0.5, rely=0.5, anchor="center", width=560)

        # ---- 標題列 ----
        top = tk.Frame(box, bg=BG)
        top.pack(fill="x")
        self.level_button_parent = top
        tk.Label(
            top, text="ことば道場", font=(zh_family(), 30, "bold"), bg=BG, fg=INK
        ).pack(side="left")
        self.level_buttons = {}
        for level in reversed(self.levels):
            button = tk.Button(
                top, text=level["name"], font=(zh_family(), 11, "bold"),
                bg=CARD, fg=MUTED, activebackground="#eef2ff", activeforeground=INK,
                relief="flat", bd=0, padx=12, pady=5, cursor="hand2",
                takefocus=0, highlightthickness=1, highlightbackground=LINE,
                command=lambda lid=level["id"]: self.switch_level(lid),
            )
            button.pack(side="right", padx=(5, 0))
            self.level_buttons[level["id"]] = button
        self._paint_levels()

        self.home_sub = tk.Label(box, text="", font=(zh_family(), 10), bg=BG, fg=MUTED)
        self.home_sub.pack(anchor="w", pady=(4, 0))

        # ---- 統計卡片 ----
        stats_row = tk.Frame(box, bg=BG)
        stats_row.pack(fill="x", pady=(20, 0))
        for i, attr in enumerate(("home_today", "home_streak", "home_due")):
            stats_row.columnconfigure(i, weight=1, uniform="stat")
            cell = tk.Frame(stats_row, bg=CARD, highlightthickness=1,
                            highlightbackground=LINE)
            cell.grid(row=0, column=i, sticky="ew", padx=(0, 8) if i < 2 else (0, 0))
            pad = tk.Frame(cell, bg=CARD, padx=14, pady=10)
            pad.pack(fill="both")
            value = tk.Label(pad, text="–", font=(zh_family(), 32, "bold"), bg=CARD, fg=INK)
            value.pack(anchor="w")
            caption = tk.Label(pad, text="", font=(zh_family(), 11), bg=CARD, fg=MUTED)
            caption.pack(anchor="w")
            setattr(self, attr, value)
            setattr(self, attr + "_cap", caption)

        self.home_today.bind("<Button-1>", self.cycle_goal)
        self.home_today_cap.bind("<Button-1>", self.cycle_goal)

        # ---- 主操作 ----
        self.home_primary = tk.Button(
            box, text="開始練習", font=(zh_family(), 16, "bold"),
            bg=ACCENT, fg="white", activebackground=ACCENT_DARK, activeforeground="white",
            relief="flat", bd=0, pady=16, cursor="hand2", takefocus=0,
            command=self._start_primary,
        )
        self.home_primary.pack(fill="x", pady=(20, 0))

        # ---- 練習方式 ----
        tk.Label(
            box, text="選擇練習方式", font=(zh_family(), 10, "bold"), bg=BG, fg=MUTED
        ).pack(anchor="w", pady=(16, 0))

        modes = tk.Frame(box, bg=BG)
        modes.pack(fill="x", pady=(6, 0))
        entries = (
            ("混合練習", "mixed"), ("日 → 中", "jp2zh"),
            ("中 → 日", "zh2jp"), ("打字練習", "typing"),
            ("例句挖空", "cloze"), ("聽寫練習", "dictation"),
            ("填充選擇", "cloze_choice"), ("錯題重做", "wrong"),
        )
        self.mode_cards: dict[str, tk.Button] = {}
        for i, (text, mode) in enumerate(entries):
            row, col = divmod(i, 2)
            modes.columnconfigure(col, weight=1, uniform="mode")
            button = tk.Button(
                modes, text=text, font=(zh_family(), 13, "bold"),
                bg=CARD, fg=INK, activebackground="#eef2ff", activeforeground=INK,
                relief="flat", bd=0, pady=12, cursor="hand2", takefocus=0,
                highlightthickness=1, highlightbackground=LINE,
                command=lambda m=mode: self.start_mode(m),
            )
            button.grid(row=row, column=col, sticky="ew", padx=(0, 8), pady=(0, 7))
            self.mode_cards[mode] = button

        # ---- 工具列 ----
        tools = tk.Frame(box, bg=BG)
        tools.pack(fill="x", pady=(10, 0))
        tool_entries = (
            ("單字簿", self.show_wordbook, "book"),
            ("自動讀句", self.toggle_auto_read, "auto"),
            ("語速設定", self.open_speed_panel, "speed"),
            ("資料管理", self.open_data_menu, "data"),
        )
        self.tool_buttons: dict[str, tk.Button] = {}
        for i, (text, command, key) in enumerate(tool_entries):
            tools.columnconfigure(i, weight=1, uniform="tool")
            button = tk.Button(
                tools, text=text, font=(zh_family(), 10),
                bg=BG, fg=MUTED, activebackground="#eef2ff", activeforeground=INK,
                relief="flat", bd=0, pady=6, cursor="hand2", takefocus=0,
                highlightthickness=0, command=command,
            )
            button.grid(row=0, column=i, sticky="ew", padx=(0, 4))
            self.tool_buttons[key] = button

        self.home_wrong_link = self.mode_cards["wrong"]
        self.home_auto_link = self.tool_buttons["auto"]

    def _update_level_texts(self) -> None:
        name = self.level["name"]
        count = len(self.words)
        self.level_badge.configure(text=f"{name} 單字")
        self.home_sub.configure(text=f"{name} 單字 · {count} 詞 · 漢字上方標假名")
        self.home_auto_link.configure(
            text="自動讀句：開" if self.prog.get("auto_read") else "自動讀句：關"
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
        self.home_wrong_link.configure(text=f"錯題重做 {wrong}" if wrong else "錯題重做")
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
