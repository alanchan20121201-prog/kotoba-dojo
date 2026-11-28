"""首頁：級別切換、每日統計、練習入口。

響應式：寬視窗（橫向）4 欄、窄視窗（直向）2 欄；
內容用 pack 填滿視窗（留固定邊距），不裁切也不過度留白。
字體依視窗大小等比縮放。
"""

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
        # pack 填滿視窗；上下各放一個 expand spacer，讓內容垂直置中，
        # 不會全部擠在上方留下大片空白。
        box = tk.Frame(self.home, bg=BG)
        self._home_box = box
        self._home_padx = 80
        box.pack(fill="both", expand=True, padx=self._home_padx, pady=20)
        self._home_layout = None
        self._home_fonts: list[list] = []
        tk.Frame(box, bg=BG).pack(fill="both", expand=True)  # 上 spacer
        self._home_bottom_spacer = tk.Frame(box, bg=BG)

        def label(parent, text, size, bold=False, **kwargs):
            font = (zh_family(), size, "bold" if bold else "normal")
            opts = {"bg": BG, "fg": INK}
            opts.update(kwargs)
            widget = tk.Label(parent, text=text, font=font, **opts)
            self._home_fonts.append([widget, size, bold])
            return widget

        def button(parent, text, size, bold=False, **kwargs):
            font = (zh_family(), size, "bold" if bold else "normal")
            opts = {"bg": CARD, "fg": INK}
            opts.update(kwargs)
            widget = tk.Button(parent, text=text, font=font, **opts)
            self._home_fonts.append([widget, size, bold])
            return widget

        content = tk.Frame(box, bg=BG)
        content.pack(fill="x")
        self._home_bottom_spacer.pack(fill="both", expand=True)  # 下 spacer
        self._home_content = content

        # ---- 標題列 ----
        top = tk.Frame(content, bg=BG)
        top.pack(fill="x")
        self.level_button_parent = top
        label(top, "ことば道場", 30, True).pack(side="left")

        self.level_buttons = {}
        for level in reversed(self.levels):
            btn = button(
                top, level["name"], 12, True, padx=12, pady=5, cursor="hand2",
                takefocus=0, highlightthickness=1, highlightbackground=LINE,
                activebackground="#eef2ff", activeforeground=INK,
                command=lambda lid=level["id"]: self.switch_level(lid),
            )
            btn.pack(side="right", padx=(5, 0))
            self.level_buttons[level["id"]] = btn
        self._paint_levels()

        self.home_sub = label(content, "", 10, False, fg=MUTED)
        self.home_sub.pack(anchor="w", pady=(4, 0))

        # ---- 統計卡片 ----
        stats_row = tk.Frame(content, bg=BG)
        stats_row.pack(fill="x", pady=(18, 0))
        for i, attr in enumerate(("home_today", "home_streak", "home_due")):
            stats_row.columnconfigure(i, weight=1, uniform="stat")
            cell = tk.Frame(stats_row, bg=CARD, highlightthickness=1,
                            highlightbackground=LINE)
            cell.grid(row=0, column=i, sticky="nsew", padx=(0, 8) if i < 2 else (0, 0))
            pad = tk.Frame(cell, bg=CARD, padx=14, pady=14)
            pad.pack(fill="both")
            value = label(pad, "–", 30, True)
            value.pack(anchor="w")
            caption = label(pad, "", 10, False, fg=MUTED)
            caption.pack(anchor="w")
            setattr(self, attr, value)
            setattr(self, attr + "_cap", caption)

        self.home_today.bind("<Button-1>", self.cycle_goal)
        self.home_today_cap.bind("<Button-1>", self.cycle_goal)

        # ---- 主操作 ----
        self.home_primary = button(
            content, "開始練習", 16, True, bg=ACCENT, fg="white",
            activebackground=ACCENT_DARK, activeforeground="white",
            relief="flat", bd=0, pady=17, cursor="hand2", takefocus=0,
            command=self._start_primary,
        )
        self.home_primary.pack(fill="x", pady=(16, 0))

        # ---- 練習方式 ----
        label(content, "選擇練習方式", 10, True, fg=MUTED).pack(anchor="w", pady=(14, 0))

        self._modes_frame = tk.Frame(content, bg=BG)
        self._modes_frame.pack(fill="x", pady=(6, 0))
        entries = (
            ("混合練習", "mixed"), ("日 → 中", "jp2zh"),
            ("中 → 日", "zh2jp"), ("打字練習", "typing"),
            ("例句挖空", "cloze"), ("聽寫練習", "dictation"),
            ("填充選擇", "cloze_choice"), ("錯題重做", "wrong"),
        )
        self.mode_cards: dict[str, tk.Button] = {}
        for text, mode in entries:
            btn = button(
                self._modes_frame, text, 12, True, relief="flat", bd=0, pady=12,
                cursor="hand2", takefocus=0,
                highlightthickness=1, highlightbackground=LINE,
                activebackground="#eef2ff", activeforeground=INK,
                command=lambda m=mode: self.start_mode(m),
            )
            self.mode_cards[mode] = btn

        # ---- 工具列 ----
        self._tools_frame = tk.Frame(content, bg=BG)
        self._tools_frame.pack(fill="x", pady=(12, 0))
        tool_entries = (
            ("單字簿", self.show_wordbook, "book"),
            ("設定", self.open_settings_panel, "settings"),
            ("文法題庫", self.start_grammar, "grammar"),
            ("資料", self.open_data_menu, "data"),
        )
        self.tool_buttons: dict[str, tk.Button] = {}
        for i, (text, command, key) in enumerate(tool_entries):
            self._tools_frame.columnconfigure(i, weight=1, uniform="tool")
            btn = button(
                self._tools_frame, text, 11, False, relief="flat", bd=0, pady=9,
                cursor="hand2", takefocus=0,
                highlightthickness=1, highlightbackground=LINE,
                activebackground="#eef2ff", activeforeground=INK, command=command,
            )
            btn.grid(row=0, column=i, sticky="ew", padx=(0, 7))
            self.tool_buttons[key] = btn

        self.home_wrong_link = self.mode_cards["wrong"]
        self._apply_layout(4, 1.0)
        self.home.bind("<Configure>", self._on_home_resize)

    def _apply_layout(self, cols: int, scale: float) -> None:
        for widget, base, bold in self._home_fonts:
            try:
                widget.configure(
                    font=(zh_family(), max(8, round(base * scale)),
                          "bold" if bold else "normal")
                )
            except tk.TclError:
                pass
        for i, btn in enumerate(self.mode_cards.values()):
            row, col = divmod(i, cols)
            btn.grid(row=row, column=col, sticky="ew", padx=(0, 7), pady=(0, 7))
        for c in range(4):
            active = c < cols
            self._modes_frame.columnconfigure(c, weight=1 if active else 0)
        # 內容最大 1040，視窗更寬時左右加內邊距；窄視窗則貼齊邊距
        width = self.home.winfo_width()
        if width < 100:
            width = self.root.winfo_width() or 1600
        avail = width - 2 * self._home_padx
        inner_pad = max(0, (avail - 1040) // 2)
        self._home_content.pack_configure(padx=inner_pad)

    def _on_home_resize(self, event=None) -> None:
        width = event.width if event is not None else self.home.winfo_width()
        height = event.height if event is not None else self.home.winfo_height()
        if width < 50 or height < 50:
            return
        wide = width >= height * 0.98
        if wide:
            cols = 4
            scale = max(0.95, min(1.32, width / 1300))
        else:
            cols = 2
            scale = max(0.9, min(1.25, width / 800))
        key = (cols, round(scale, 2))
        if key == self._home_layout:
            return
        self._home_layout = key
        self._apply_layout(cols, scale)

    def _update_level_texts(self) -> None:
        name = self.level["name"]
        count = len(self.words)
        self.level_badge.configure(text=f"{name} 單字")
        self.home_sub.configure(text=f"{name} 單字 · {count} 詞 · 漢字上方標假名")

    def toggle_auto_read(self) -> None:
        self.prog["auto_read"] = not bool(self.prog.get("auto_read"))
        self._mark_dirty()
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
        self.home_wrong_link.configure(text=f"錯題 {wrong}" if wrong else "錯題重做")
        self.home_primary.configure(text=f"開始複習（{due}）" if due else "開始練習")
        if hasattr(self, "book"):
            self.book.place_forget()
        self._page = "home"
        if self._search_job is not None:
            self.root.after_cancel(self._search_job)
            self._search_job = None
        self.home.place(x=0, y=0, relwidth=1, relheight=1)
        self.home.lift()
        self.root.after_idle(lambda: self._on_home_resize())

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
