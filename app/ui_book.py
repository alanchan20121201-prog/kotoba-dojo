"""單字簿：虚拟捲動、即時搜尋、詞性與錯題篩選。"""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from typing import TYPE_CHECKING

from . import audio
from .ruby import jp_family, zh_family
from .theme import ACCENT, BG, CARD, INK, LINE, MUTED

if TYPE_CHECKING:
    from .ui import App


class BookMixin:
    ROW_H = 56
    POS_FILTERS = (
        ("全部", ""),
        ("名詞", "名詞"),
        ("動詞", "動詞"),
        ("い形容詞", "い形容詞"),
        ("な形容詞", "な形容詞"),
        ("副詞", "副詞"),
        ("其他", "其他"),
    )

    def _build_wordbook(self) -> None:  # type: ignore[name-defined]
        self: "App"
        self.book = tk.Frame(self.root, bg=BG)

        top = tk.Frame(self.book, bg=BG, padx=30, pady=16)
        top.pack(fill="x")
        tk.Button(
            top, text="← 首頁", font=(zh_family(), 10), bg=BG, fg=MUTED,
            relief="flat", bd=0, cursor="hand2", takefocus=0,
            activebackground=BG, command=self.show_home,
        ).pack(side="left")
        tk.Label(top, text="單字簿", font=(zh_family(), 18, "bold"), bg=BG, fg=INK).pack(
            side="left", padx=(14, 0)
        )
        self.book_count = tk.Label(top, text="", font=(zh_family(), 10), bg=BG, fg=MUTED)
        self.book_count.pack(side="right")

        search_row = tk.Frame(self.book, bg=BG, padx=30)
        search_row.pack(fill="x")
        self.search_var = tk.StringVar()
        entry = tk.Entry(
            search_row, textvariable=self.search_var, font=(zh_family(), 13),
            bg=CARD, fg=INK, relief="flat", bd=0, highlightthickness=1,
            highlightbackground=LINE, highlightcolor=ACCENT, insertbackground=INK,
        )
        entry.pack(fill="x", ipady=8)
        tk.Label(
            search_row, text="輸入漢字、假名或中文即時篩選　·　點左側讀生字、右側讀例句　·　Esc 回首頁",
            font=(zh_family(), 9), bg=BG, fg=MUTED,
        ).pack(anchor="w", pady=(6, 0))
        self.search_entry = entry
        self.search_var.trace_add("write", lambda *_: self._schedule_search())

        filter_row = tk.Frame(self.book, bg=BG, padx=30)
        filter_row.pack(fill="x", pady=(8, 0))
        self.filter_buttons: dict[str, tk.Button] = {}
        for text, key in self.POS_FILTERS:
            button = tk.Button(
                filter_row, text=text, font=(zh_family(), 10), bg=BG, fg=MUTED,
                activebackground=LINE, activeforeground=INK, relief="flat", bd=0,
                padx=8, pady=3, cursor="hand2", takefocus=0, highlightthickness=0,
                command=lambda k=key: self._set_filter(k),
            )
            button.pack(side="left", padx=(0, 4))
            self.filter_buttons[key] = button
        self.wrong_only_btn = tk.Button(
            filter_row, text="只看錯題", font=(zh_family(), 10), bg=BG, fg=MUTED,
            activebackground=LINE, activeforeground=INK, relief="flat", bd=0,
            padx=8, pady=3, cursor="hand2", takefocus=0, highlightthickness=0,
            command=self._toggle_wrong_only,
        )
        self.wrong_only_btn.pack(side="right")
        self.filter_pos = ""
        self.wrong_only = False

        # 熟練度分級（依 Leitner box）
        level_row = tk.Frame(self.book, bg=BG, padx=30)
        level_row.pack(fill="x", pady=(4, 0))
        tk.Label(
            level_row, text="熟練度", font=(zh_family(), 10), bg=BG, fg=MUTED
        ).pack(side="left", padx=(0, 6))
        self.prof_buttons: dict[str, tk.Button] = {}
        for text, key in (("全部", ""), ("未學", "new"), ("生疏", "weak"),
                          ("熟悉", "ok"), ("精通", "master")):
            button = tk.Button(
                level_row, text=text, font=(zh_family(), 10), bg=BG, fg=MUTED,
                activebackground=LINE, activeforeground=INK, relief="flat", bd=0,
                padx=10, pady=3, cursor="hand2", takefocus=0, highlightthickness=0,
                command=lambda k=key: self._set_level_filter(k),
            )
            button.pack(side="left", padx=(0, 4))
            self.prof_buttons[key] = button
        self.level_filter = ""
        self._paint_filters()

        wrap = tk.Frame(self.book, bg=BG)
        wrap.pack(fill="both", expand=True, padx=30, pady=(12, 16))
        self.book_canvas = tk.Canvas(wrap, bg=BG, highlightthickness=0, bd=0)
        scroll = tk.Scrollbar(wrap, orient="vertical", command=self._book_yview)
        self.book_canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.book_canvas.pack(side="left", fill="both", expand=True)
        self.book_canvas.bind("<Configure>", lambda e: self._draw_visible())
        self.book_canvas.bind("<Button-1>", self._book_click)
        self.root.bind_all("<MouseWheel>", self._on_wheel)

        self._search_job = None
        self._drawn_key = None
        self._filtered = []
        # 行高依 DPI 縮放調整，避免放大後文字重疊
        scaling = float(self.root.tk.call("tk", "scaling"))
        self.ROW_H = max(72, int(46 * scaling))
        self._f_base = tkfont.Font(family=jp_family(), size=20)
        self._f_ruby = tkfont.Font(family=jp_family(), size=9)
        self._f_mean = tkfont.Font(family=zh_family(), size=12)
        self._f_jp = tkfont.Font(family=jp_family(), size=10)
        self._f_zh = tkfont.Font(family=zh_family(), size=9)

    def _paint_filters(self) -> None:
        for key, button in getattr(self, "filter_buttons", {}).items():
            active = key == self.filter_pos
            button.configure(
                bg=ACCENT if active else BG,
                fg="white" if active else MUTED,
                activebackground=ACCENT if active else LINE,
                activeforeground="white" if active else INK,
            )
        for key, button in getattr(self, "prof_buttons", {}).items():
            active = key == self.level_filter
            button.configure(
                bg=ACCENT if active else BG,
                fg="white" if active else MUTED,
                activebackground=ACCENT if active else LINE,
                activeforeground="white" if active else INK,
            )
        self.wrong_only_btn.configure(
            bg=ACCENT if self.wrong_only else BG,
            fg="white" if self.wrong_only else MUTED,
            activebackground=ACCENT if self.wrong_only else LINE,
            activeforeground="white" if self.wrong_only else INK,
        )

    def _set_filter(self, key: str) -> None:
        self.filter_pos = key
        self._paint_filters()
        self._render_book(self.search_var.get())

    def _set_level_filter(self, key: str) -> None:
        self.level_filter = key
        self._paint_filters()
        self._render_book(self.search_var.get())

    def _toggle_wrong_only(self) -> None:
        self.wrong_only = not self.wrong_only
        self._paint_filters()
        self._render_book(self.search_var.get())

    def show_wordbook(self) -> None:
        self._flush_progress()
        if not hasattr(self, "book_canvas"):
            self._build_wordbook()
        self._page = "book"
        self._render_book(self.search_var.get())
        self.book.place(x=0, y=0, relwidth=1, relheight=1)
        self.book.lift()
        self.search_entry.focus_set()

    def _book_click(self, event: tk.Event) -> None:
        if not self._filtered:
            return
        index = int(self.book_canvas.canvasy(event.y) // self.ROW_H)
        if 0 <= index < len(self._filtered):
            word = self._filtered[index]
            # 點左側讀生字，點右側例句區讀句子
            example_x = 286
            target = (
                self._audio_path(word, True)
                if self.book_canvas.canvasx(event.x) >= example_x
                else self._audio_path(word, False)
            )
            if target is None:
                target = self._audio_path(word, False)
            if target is not None:
                audio.play(target, rate=self.prog.get("rate", 1.0))

    def _schedule_search(self) -> None:
        if self._search_job is not None:
            self.root.after_cancel(self._search_job)
        self._search_job = self.root.after(150, lambda: self._render_book(self.search_var.get()))

    def _book_yview(self, *args) -> None:
        self.book_canvas.yview(*args)
        self._draw_visible()

    def _on_wheel(self, event: tk.Event) -> None:
        if self._page == "home" and hasattr(self, "_home_canvas"):
            self._home_canvas.yview_scroll(int(-event.delta / 120), "units")
            return
        if self._page != "book":
            return
        self.book_canvas.yview_scroll(int(-event.delta / 120), "units")
        self._draw_visible()

    def _render_book(self, query: str) -> None:
        self._search_job = None
        text = query.strip().lower()
        matched = [
            w for w in self.words
            if not text
            or text in w.written.lower()
            or text in w.kana
            or text in w.meaning.lower()
        ]

        if self.filter_pos == "其他":
            common = {"名詞", "動詞", "い形容詞", "な形容詞", "副詞"}
            matched = [w for w in matched if w.pos not in common]
        elif self.filter_pos:
            matched = [w for w in matched if w.pos == self.filter_pos]

        if self.wrong_only:
            wrong_ids = set(self.prog.get("wrong", []))
            matched = [w for w in matched if w.id in wrong_ids]

        if self.level_filter:
            records = self.prog.get("words", {})
            ranges = {"new": None, "weak": (0, 1), "ok": (2, 3), "master": (4, 5)}

            def in_level(word) -> bool:
                record = records.get(word.id)
                box = record.get("box", 0) if isinstance(record, dict) else None
                key = self.level_filter
                if key == "new":
                    return box is None
                low, high = ranges[key]
                return box is not None and low <= box <= high

            matched = [w for w in matched if in_level(w)]

        matched.sort(key=lambda w: w.kana)
        self._filtered = matched

        self.book_count.configure(text=f"{len(matched)} 筆")
        self.book_canvas.yview_moveto(0)
        self._drawn_key = None
        self._draw_visible()

    def _draw_visible(self, force: bool = False) -> None:
        """只畫視窗內看得到的列；列範圍沒變就不重畫，捲動才不會卡。"""
        canvas = self.book_canvas
        width = canvas.winfo_width()
        if width <= 1:
            return

        total = len(self._filtered)
        height = max(self.ROW_H * total, canvas.winfo_height())
        canvas.configure(scrollregion=(0, 0, width, height))

        top = canvas.canvasy(0)
        first = max(0, int(top // self.ROW_H) - 1)
        last = min(total, int((top + canvas.winfo_height()) // self.ROW_H) + 2)
        key = (width, total, first, last, id(self._filtered))
        if not force and key == self._drawn_key:
            return

        canvas.delete("row")
        self._drawn_key = key

        if total == 0:
            canvas.create_text(
                width / 2, 90, text="找不到符合的單字",
                font=self._f_mean, fill=MUTED, tags="row",
            )
            return

        for index in range(first, last):
            self._draw_row(index, width)

    def _draw_row(self, index: int, width: int) -> None:
        canvas = self.book_canvas
        word = self._filtered[index]
        rh = self.ROW_H
        y = index * rh

        canvas.create_rectangle(
            6, y + 2, width - 6, y + rh - 2,
            fill=CARD, outline=LINE, tags="row",
        )

        x = 20.0
        for text, reading in word.segments:
            base_w = self._f_base.measure(text)
            ruby_w = self._f_ruby.measure(reading) if reading else 0
            token = max(base_w, ruby_w)
            center = x + token / 2
            if reading:
                canvas.create_text(
                    center, y + rh * 0.08, text=reading, font=self._f_ruby,
                    fill=MUTED, anchor="n", tags="row",
                )
            canvas.create_text(
                center, y + rh * 0.30, text=text, font=self._f_base,
                fill=INK, anchor="n", tags="row",
            )
            x += token

        canvas.create_text(
            176, y + rh * 0.5, text=word.meaning, font=self._f_mean,
            fill=INK, anchor="w", tags="row",
        )
        wrap_width = max(width - 300, 160)
        canvas.create_text(
            286, y + rh * 0.14, text=word.ex_jp, font=self._f_jp,
            fill="#4b5563", anchor="nw", width=wrap_width, tags="row",
        )
        canvas.create_text(
            286, y + rh * 0.58, text=word.ex_zh, font=self._f_zh,
            fill=MUTED, anchor="nw", width=wrap_width, tags="row",
        )

        # 右側熟練度標記
        record = self.prog.get("words", {}).get(word.id)
        if isinstance(record, dict):
            box = int(record.get("box", 0))
            labels = ("生疏", "生疏", "熟悉", "熟悉", "精通", "精通")
            colors = ("#cf222e", "#cf222e", "#bf8700", "#bf8700", "#1a7f37", "#1a7f37")
        else:
            labels = colors = None
        canvas.create_text(
            width - 16, y + rh * 0.5,
            text=labels[box] if labels else "未學",
            font=self._f_zh,
            fill=colors[box] if colors else MUTED,
            anchor="e", tags="row",
        )
