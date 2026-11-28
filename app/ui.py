from __future__ import annotations

import csv
import os
import sys
import tkinter as tk
import tkinter.font as tkfont
from html import escape
from pathlib import Path
from tkinter import filedialog, messagebox

from types import SimpleNamespace

from . import progress, srs, stats, tts
from .quiz import QuestionFactory
from .typing import accepts, cloze_prompt
from .ruby import RubyCanvas, jp_family, zh_family
from .words import load_levels, load_words

if getattr(sys, "frozen", False):
    # 打包後：詞表就放在 exe 旁邊，方便使用者直接改 JSON
    BASE = Path(sys.executable).resolve().parent
else:
    BASE = Path(__file__).resolve().parent.parent

BG = "#f4f5f7"
CARD = "#ffffff"
INK = "#1f2328"
MUTED = "#8a9199"
LINE = "#e3e6ea"
ACCENT = "#2f6fed"
ACCENT_DARK = "#2559c4"
OK_BG, OK_FG = "#e8f5ec", "#1a7f37"
NG_BG, NG_FG = "#fdecec", "#cf222e"

MODES = (
    ("mixed", "混合"),
    ("jp2zh", "日 → 中"),
    ("zh2jp", "中 → 日"),
    ("review", "複習"),
    ("wrong", "錯題"),
)


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.data_dir = BASE / "data"
        self.levels = load_levels(self.data_dir)
        self.level = self.levels[0]
        try:
            self.words = load_words(self._words_path())
        except Exception as exc:  # 詞表缺失或格式錯誤時給出可讀提示，而不是直接閃退
            messagebox.showerror(
                "詞表載入失敗",
                str(exc) + "\n\n請檢查 data/" + self.level["dir"] + "/words.json",
            )
            raise SystemExit(1)

        self.factory = QuestionFactory(self.words)
        self.progress_path = self._progress_path()
        self.prog = progress.load(self.progress_path)

        self._page = "home"
        self.mode = "mixed"
        self.question = None
        self.locked = True
        self.index = 0

        self._build()
        self._bind_keys()
        self._fit_window()
        self.show_home()
        tts.probe_async(None)
        self.root.after(400, self._poll_tts)

    def _words_path(self) -> Path:
        return self.data_dir / self.level["dir"] / "words.json"

    def _progress_path(self) -> Path:
        return self.data_dir / self.level["dir"] / "progress.json"

    def switch_level(self, level_id: str) -> None:
        level = next((l for l in self.levels if l["id"] == level_id), None)
        if level is None or level_id == self.level["id"]:
            return
        self.level = level
        try:
            self.words = load_words(self._words_path())
        except Exception as exc:
            messagebox.showerror("詞表載入失敗", str(exc), parent=self.root)
            return
        self.factory = QuestionFactory(self.words)
        self.progress_path = self._progress_path()
        self.prog = progress.load(self.progress_path)
        self.question = None
        self.locked = True
        self.index = 0
        self._paint_levels()
        self._paint_modes()
        self._update_stats()
        self.show_home()

    def _paint_levels(self) -> None:
        for level_id, button in self.level_buttons.items():
            active = level_id == self.level["id"]
            button.configure(
                fg=INK if active else MUTED,
                font=(zh_family(), 11, "bold" if active else "normal"),
            )

    # ---------- 介面 ----------

    def _build(self) -> None:
        self.root.configure(bg=BG)
        outer = tk.Frame(self.root, bg=BG, padx=24, pady=16)
        outer.pack(fill="both", expand=True)

        head = tk.Frame(outer, bg=BG)
        head.pack(fill="x")
        tk.Label(
            head, text="ことば道場", font=(zh_family(), 20, "bold"), bg=BG, fg=INK
        ).pack(side="left")
        self.level_badge = tk.Label(
            head, text="", font=(zh_family(), 11), bg=BG, fg=MUTED
        )
        self.level_badge.pack(side="left", padx=(10, 0), pady=(8, 0))

        mode_row = tk.Frame(outer, bg=BG)
        mode_row.pack(fill="x", pady=(6, 0))
        self.mode_buttons: dict[str, tk.Button] = {}
        for key, text in MODES:
            button = tk.Button(
                mode_row,
                text=text,
                font=(zh_family(), 10),
                command=lambda k=key: self.set_mode(k),
                relief="flat",
                bd=0,
                padx=10,
                pady=4,
                cursor="hand2",
                takefocus=0,
                highlightthickness=0,
            )
            button.pack(side="left", padx=(0, 6))
            self.mode_buttons[key] = button
        self._paint_modes()

        strip = tk.Frame(outer, bg=BG)
        strip.pack(fill="x", pady=(10, 0))
        self.today_label = tk.Label(
            strip, text="今日 0 / 30", font=(zh_family(), 11, "bold"), bg=BG, fg=INK,
            cursor="hand2",
        )
        self.today_label.pack(side="left")
        self.today_label.bind("<Button-1>", self.cycle_goal)

        self.bar = tk.Canvas(strip, width=140, height=8, bg=LINE, highlightthickness=0, bd=0)
        self.bar.pack(side="left", padx=(10, 12))

        self.streak_label = tk.Label(
            strip, text="連續 0 天", font=(zh_family(), 10), bg=BG, fg=MUTED
        )
        self.streak_label.pack(side="left")

        self.due_label = tk.Label(
            strip, text="", font=(zh_family(), 10), bg=BG, fg=MUTED
        )
        self.due_label.pack(side="right")

        card = tk.Frame(outer, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        card.pack(fill="both", expand=True, pady=(10, 0))

        inner = tk.Frame(card, bg=CARD, padx=30, pady=10)
        inner.pack(fill="both", expand=True)

        self.hint = tk.Label(
            inner, text="", font=(zh_family(), 11), bg=CARD, fg=MUTED, anchor="w"
        )
        self.hint.pack(fill="x")

        stage = tk.Frame(inner, bg=CARD, height=96)
        stage.pack(fill="both", expand=True, pady=(4, 0))
        stage.pack_propagate(False)

        self.ruby_big = RubyCanvas(stage, base_size=36, ruby_size=15, bg=CARD, ink=INK)
        self.zh_text = tk.Label(
            stage, text="", font=(zh_family(), 32), bg=CARD, fg=INK, wraplength=640
        )

        # 固定高度的揭示區：答題前後不改變版面，避免按鈕被擠出畫面
        self.reveal = tk.Frame(inner, bg=CARD, height=124)
        self.reveal.pack(fill="x")
        self.reveal.pack_propagate(False)
        box = tk.Frame(self.reveal, bg=CARD)
        box.place(relx=0.5, rely=0.5, anchor="center")

        self.ruby_small = RubyCanvas(
            box, base_size=18, ruby_size=9, bg=CARD, ink=INK, ruby_ink=MUTED
        )
        self.meta = tk.Label(box, text="", font=(zh_family(), 11), bg=CARD, fg=MUTED)
        self.meta.pack(pady=(2, 0))
        self.example = tk.Label(
            box, text="", font=(zh_family(), 10), bg=CARD, fg="#8a9199",
            wraplength=660, justify="center",
        )
        self.example.pack(pady=(4, 0))
        self.speak_button = tk.Button(
            box, text="朗讀例句", font=(zh_family(), 9), bg=CARD, fg=ACCENT,
            relief="flat", bd=0, cursor="hand2", takefocus=0,
            activebackground=CARD, activeforeground=ACCENT,
            command=self.speak_example,
        )

        self.options_frame = tk.Frame(outer, bg=BG)
        self.options_frame.pack(fill="x", pady=(10, 0))

        self.option_buttons: list[tk.Button] = []
        for i in range(4):
            button = tk.Button(
                self.options_frame,
                text="",
                anchor="w",
                font=(zh_family(), 16),
                bg=CARD,
                fg=INK,
                activebackground="#eef2ff",
                activeforeground=INK,
                disabledforeground=MUTED,
                relief="flat",
                bd=0,
                padx=22,
                pady=8,
                cursor="hand2",
                takefocus=0,
                highlightthickness=1,
                highlightbackground=LINE,
                highlightcolor=LINE,
                command=lambda i=i: self.choose(i),
            )
            button.pack(fill="x", pady=3)
            self.option_buttons.append(button)

        self.input_frame = tk.Frame(outer, bg=BG)
        self.answer_var = tk.StringVar()
        self.answer_entry = tk.Entry(
            self.input_frame, textvariable=self.answer_var, font=(jp_family(), 20),
            bg=CARD, fg=INK, relief="flat", bd=0, highlightthickness=1,
            highlightbackground=LINE, highlightcolor=ACCENT, insertbackground=INK,
            justify="center",
        )
        self.answer_entry.pack(side="left", fill="x", expand=True, ipady=10)
        self.answer_entry.bind("<Return>", self._on_entry_return)
        tk.Button(
            self.input_frame, text="確認  Enter", font=(zh_family(), 11, "bold"),
            bg=ACCENT, fg="white", activebackground=ACCENT_DARK, activeforeground="white",
            relief="flat", bd=0, padx=18, pady=9, cursor="hand2", takefocus=0,
            command=self.submit_typed,
        ).pack(side="left", padx=(10, 0))

        self.feedback = tk.Label(
            outer, text="", font=(zh_family(), 12, "bold"), bg=BG, fg=MUTED, anchor="w"
        )
        self.feedback.pack(fill="x", pady=(6, 0))

        foot = tk.Frame(outer, bg=BG)
        foot.pack(fill="x", pady=(6, 0))
        self.stats = tk.Label(
            foot, text="", font=(zh_family(), 10), bg=BG, fg=MUTED, anchor="w"
        )
        self.stats.pack(side="left")

        self.next_button = tk.Button(
            foot,
            text="下一題  Enter",
            font=(zh_family(), 11, "bold"),
            bg=ACCENT,
            fg="white",
            activebackground=ACCENT_DARK,
            activeforeground="white",
            relief="flat",
            bd=0,
            padx=20,
            pady=7,
            cursor="hand2",
            takefocus=0,
            command=self.next_question,
        )
        self.next_button.pack(side="right")

        tk.Button(
            foot,
            text="重置",
            font=(zh_family(), 10),
            bg=BG,
            fg=MUTED,
            relief="flat",
            bd=0,
            cursor="hand2",
            takefocus=0,
            activebackground=BG,
            command=self.reset_stats,
        ).pack(side="right", padx=(10, 0))

        self.export_button = tk.Button(
            foot,
            text="匯出",
            font=(zh_family(), 10),
            bg=BG,
            fg=MUTED,
            relief="flat",
            bd=0,
            cursor="hand2",
            takefocus=0,
            activebackground=BG,
            command=self.open_export_menu,
        )
        self.export_button.pack(side="right", padx=(10, 0))

        tk.Button(
            foot,
            text="有問題",
            font=(zh_family(), 10),
            bg=BG,
            fg=MUTED,
            relief="flat",
            bd=0,
            cursor="hand2",
            takefocus=0,
            activebackground=BG,
            command=self.report_issue,
        ).pack(side="right", padx=(10, 0))

        tk.Button(
            foot,
            text="首頁",
            font=(zh_family(), 10),
            bg=BG,
            fg=MUTED,
            relief="flat",
            bd=0,
            cursor="hand2",
            takefocus=0,
            activebackground=BG,
            command=self.show_home,
        ).pack(side="right", padx=(10, 0))

        self._update_stats()
        self._build_home()
        self._build_wordbook()

    def _fit_window(self) -> None:
        """依內容實際所需尺寸撐開視窗，相容 100%／125%／150% 系統縮放。"""
        self.root.update_idletasks()
        width = max(820, self.root.winfo_reqwidth())
        height = max(700, self.root.winfo_reqheight())
        self.root.geometry(f"{width}x{height}")

    def _paint_modes(self) -> None:
        wrong_count = len(self.prog.get("wrong", []))
        review_count = len(self._review_ids())
        labels = dict(MODES)
        for key, button in self.mode_buttons.items():
            text = labels[key]
            if key == "wrong" and wrong_count:
                text = f"錯題 {wrong_count}"
            elif key == "review" and review_count:
                text = f"複習 {review_count}"
            button.configure(text=text)
            if key == self.mode:
                button.configure(
                    bg=ACCENT, fg="white", activebackground=ACCENT_DARK,
                    activeforeground="white",
                )
            else:
                button.configure(
                    bg=BG, fg=MUTED, activebackground=LINE, activeforeground=INK
                )

    def _review_ids(self) -> list[str]:
        """到期且仍在詞表裡的詞。"""
        known = {w.id for w in self.words}
        return [i for i in srs.due_ids(self.prog) if i in known]

    def _bind_keys(self) -> None:
        self.root.bind("<Key>", self._on_key)

    # ---------- 流程 ----------

    def set_mode(self, mode: str) -> None:
        if mode == self.mode:
            return
        self.mode = mode
        self._paint_modes()
        self.next_question()

    def next_question(self) -> None:
        if self.mode in ("typing", "cloze"):
            self._start_typed()
            return

        self.input_frame.pack_forget()
        if not self.options_frame.winfo_ismapped():
            self.options_frame.pack(fill="x", pady=(10, 0))

        if self.mode == "wrong":
            wrong_ids = set(self.prog.get("wrong", []))
            if not wrong_ids:
                self._show_empty("wrong")
                return
            self.question = self.factory.next(None, only_ids=wrong_ids)
        elif self.mode == "review":
            due = self._review_ids()
            if not due:
                self._show_empty("review")
                return
            self.question = self.factory.next(None, only_ids=set(due[:40]))
        else:
            self.question = self.factory.next(None if self.mode == "mixed" else self.mode)

        self.locked = False
        self.index += 1

        q = self.question
        self.zh_text.configure(font=(zh_family(), 32))
        if q.direction == "jp2zh":
            self.hint.configure(text="這個日文詞的中文意思是？")
            self.zh_text.pack_forget()
            self.ruby_big.pack(fill="both", expand=True)
            self.ruby_big.show(q.word.segments)
        else:
            self.hint.configure(text="對應的日文是哪一個？")
            self.ruby_big.pack_forget()
            self.zh_text.configure(text=q.word.meaning)
            self.zh_text.pack(fill="both", expand=True)

        self.ruby_small.pack_forget()
        self.meta.configure(text="")
        self.example.configure(text="")
        self.feedback.configure(text="選擇 1 – 4 作答，Enter 進入下一題", fg=MUTED)

        option_font = (zh_family(), 16) if q.direction == "jp2zh" else (jp_family(), 16)

        for i, button in enumerate(self.option_buttons):
            button.configure(
                text=f"{i + 1}    {q.options[i]}",
                bg=CARD,
                fg=INK,
                state="normal",
                disabledforeground=MUTED,
                font=option_font,
            )
        self._update_stats()

    def _show_empty(self, mode: str) -> None:
        self.question = None
        self.locked = True
        if mode == "review":
            self.hint.configure(text="間隔複習")
            title, note = "目前沒有到期的複習", "排定的複習時間還沒到，先去練新詞吧"
        else:
            self.hint.configure(text="錯題本")
            title, note = "目前沒有錯題", "先去做幾題，答錯的題目會自動收進來"
        self.ruby_big.pack_forget()
        self.ruby_small.pack_forget()
        self.meta.configure(text="")
        self.zh_text.configure(text=title, font=(zh_family(), 20))
        self.zh_text.pack(fill="both", expand=True)
        for button in self.option_buttons:
            button.configure(text="—", bg=CARD, state="disabled", font=(zh_family(), 16))
        self.feedback.configure(text=note, fg=MUTED)
        self._update_stats()

    def choose(self, index: int) -> None:
        if self.locked or self.question is None or self.mode in ("typing", "cloze"):
            return
        q = self.question
        correct = index == q.answer_index

        for i, button in enumerate(self.option_buttons):
            button.configure(state="disabled")
            if i == q.answer_index:
                button.configure(bg=OK_BG, disabledforeground=OK_FG)
            elif i == index:
                button.configure(bg=NG_BG, disabledforeground=NG_FG)
            else:
                button.configure(bg=CARD, disabledforeground=MUTED)

        self._finish(correct, q.answer_text)

    def _on_entry_return(self, _event=None) -> str:
        self.submit_typed()
        return "break"

    def submit_typed(self) -> None:
        if self.locked or self.question is None:
            return
        if self.mode not in ("typing", "cloze"):
            return
        if not self.answer_var.get().strip():
            self.feedback.configure(text="請先輸入答案再按 Enter", fg=MUTED)
            return
        correct = accepts(self.answer_var.get(), self.question.word)
        self._finish(correct, self.question.word.kana)

    def _finish(self, correct: bool, answer_text: str) -> None:
        self.locked = True
        q = self.question

        self.ruby_small.show(q.word.segments)
        self.meta.configure(text=f"{q.word.kana}   ·   {q.word.meaning}")
        if q.word.ex_jp:
            self.example.configure(text=f"{q.word.ex_jp}   {q.word.ex_zh}")
        else:
            self.example.configure(text="")

        if tts.voice() and q.word.ex_jp:
            self.speak_button.pack(pady=(4, 0))
        else:
            self.speak_button.pack_forget()

        has_ruby = any(reading for _text, reading in q.word.segments)
        show_small = has_ruby and (q.direction == "zh2jp" or self.mode in ("typing", "cloze"))
        if show_small:
            self.ruby_small.pack(before=self.meta)
        else:
            self.ruby_small.pack_forget()

        label = self._record(q.word, correct)
        if correct:
            text = "正確" if not label else f"正確　{label}後再複習"
            self.feedback.configure(text=text, fg=OK_FG)
        else:
            self.feedback.configure(text=f"錯了，正確答案是「{answer_text}」", fg=NG_FG)

        if stats.today_count(self.prog) == stats.goal(self.prog):
            self.feedback.configure(text=self.feedback.cget("text") + "　今日目標達成")

    def _start_typed(self) -> None:
        word = self.factory.pick_word()
        self.question = SimpleNamespace(
            word=word, direction="typed", options=(), answer_index=-1,
            answer_text=word.kana,
        )
        self.locked = False
        self.index += 1

        self.ruby_big.pack_forget()
        self.ruby_small.pack_forget()
        self.meta.configure(text="")
        self.example.configure(text="")
        self.speak_button.pack_forget()

        if self.mode == "cloze":
            prompt = cloze_prompt(word)
            if prompt is None:
                prompt = word.meaning
                self.hint.configure(text="看中文，打出對應的日文（假名）")
                self.zh_text.configure(text=prompt, font=(zh_family(), 30))
            else:
                self.hint.configure(text="例句挖空，打出缺的詞（假名）")
                self.zh_text.configure(text=prompt, font=(zh_family(), 18))
        else:
            self.hint.configure(text="看中文，打出對應的日文（假名）")
            self.zh_text.configure(text=word.meaning, font=(zh_family(), 30))
        self.zh_text.pack(fill="both", expand=True)

        self.options_frame.pack_forget()
        self.input_frame.pack(fill="x", pady=(10, 0), before=self.feedback)
        self.answer_var.set("")
        self.answer_entry.focus_set()
        self.feedback.configure(text="輸入假名後按 Enter（漢字也接受）", fg=MUTED)
        self._update_stats()

    def _poll_tts(self) -> None:
        if tts.voice():
            self._on_tts_ready(tts.voice())
            return
        if not tts.ready():
            self.root.after(400, self._poll_tts)

    def _on_tts_ready(self, voice) -> None:
        if not voice:
            self.speak_button.pack_forget()
            return
        if self._page == "quiz" and self.question is not None and self.question.word.ex_jp:
            self.speak_button.pack(pady=(4, 0))

    def speak_example(self) -> None:
        if self.question is None:
            return
        text = self.question.word.ex_jp or self.question.word.written
        tts.speak(text)

    def report_issue(self) -> None:
        if self.question is None:
            self.feedback.configure(text="目前沒有題目可以回報", fg=MUTED)
            return
        from datetime import datetime

        path = self.data_dir / self.level["dir"] / "reports.log"
        word = self.question.word
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with open(path, "a", encoding="utf-8") as handle:
                handle.write(f"{stamp} | {word.id} | {word.display} | {word.meaning} | {self.mode}\n")
        except OSError:
            self.feedback.configure(text="回報寫入失敗", fg=NG_FG)
            return
        self.feedback.configure(text=f"已記錄「{word.written}」，謝謝", fg=MUTED)

    def reset_stats(self) -> None:
        if not messagebox.askyesno("重置統計", "清空累計答題紀錄？", parent=self.root):
            return
        self.prog = {"answered": 0, "correct": 0, "words": {}, "wrong": [], "daily": {}, "goal": 30}
        progress.save(self.progress_path, self.prog)
        self.index = 0
        self._paint_modes()
        self._update_stats()

    # ---------- 首頁 ----------

    def _build_home(self) -> None:
        self.home = tk.Frame(self.root, bg=BG)
        box = tk.Frame(self.home, bg=BG)
        box.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.78)

        top = tk.Frame(box, bg=BG)
        top.pack(fill="x")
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
        secondary = (
            ("隨機練習", "mixed"), ("日 → 中", "jp2zh"), ("中 → 日", "zh2jp"),
            ("打字", "typing"), ("例句挖空", "cloze"),
        )
        for i, (text, mode) in enumerate(secondary):
            if i:
                tk.Label(links, text="·", font=(zh_family(), 10), bg=BG, fg=LINE).pack(
                    side="left", padx=4
                )
            tk.Button(
                links, text=text, font=(zh_family(), 10), bg=BG, fg=MUTED,
                activebackground=BG, activeforeground=INK, relief="flat", bd=0,
                padx=2, pady=2, cursor="hand2", takefocus=0, highlightthickness=0,
                command=lambda m=mode: self.start_mode(m),
            ).pack(side="left")

        tk.Label(links, text="·", font=(zh_family(), 10), bg=BG, fg=LINE).pack(
            side="left", padx=4
        )
        self.home_wrong_link = tk.Button(
            links, text="錯題", font=(zh_family(), 10), bg=BG, fg=MUTED,
            activebackground=BG, activeforeground=INK, relief="flat", bd=0,
            padx=2, pady=2, cursor="hand2", takefocus=0, highlightthickness=0,
            command=lambda: self.start_mode("wrong"),
        )
        self.home_wrong_link.pack(side="left")

        tk.Button(
            box, text="單字簿　搜尋全部單字 →", font=(zh_family(), 10),
            bg=BG, fg=MUTED, activebackground=BG, activeforeground=INK,
            relief="flat", bd=0, pady=4, cursor="hand2", takefocus=0,
            highlightthickness=0, anchor="w", command=self.show_wordbook,
        ).pack(fill="x", pady=(22, 0))

    def _update_level_texts(self) -> None:
        name = self.level["name"]
        count = len(self.words)
        self.level_badge.configure(text=f"{name} 單字")
        self.home_sub.configure(text=f"{name} 單字 · {count} 詞 · 漢字上方標假名")

    def show_home(self) -> None:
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
        self._page = "quiz"
        if self._search_job is not None:
            self.root.after_cancel(self._search_job)
            self._search_job = None
        self.home.place_forget()
        self.book.place_forget()
        self.mode = mode
        self._paint_modes()
        self.next_question()

    # ---------- 單字簿 ----------

    ROW_H = 56

    def _build_wordbook(self) -> None:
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
            search_row, text="輸入漢字、假名或中文即時篩選　·　Esc 回首頁",
            font=(zh_family(), 9), bg=BG, fg=MUTED,
        ).pack(anchor="w", pady=(6, 0))
        self.search_entry = entry
        self.search_var.trace_add("write", lambda *_: self._schedule_search())

        wrap = tk.Frame(self.book, bg=BG)
        wrap.pack(fill="both", expand=True, padx=30, pady=(12, 16))
        self.book_canvas = tk.Canvas(wrap, bg=BG, highlightthickness=0, bd=0)
        scroll = tk.Scrollbar(wrap, orient="vertical", command=self._book_yview)
        self.book_canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.book_canvas.pack(side="left", fill="both", expand=True)
        self.book_canvas.bind("<Configure>", lambda e: self._draw_visible())
        self.root.bind_all("<MouseWheel>", self._on_wheel)

        self._search_job = None
        self._drawn_key = None
        self._filtered = list(self.words)
        self._f_base = tkfont.Font(family=jp_family(), size=20)
        self._f_ruby = tkfont.Font(family=jp_family(), size=9)
        self._f_mean = tkfont.Font(family=zh_family(), size=12)
        self._f_jp = tkfont.Font(family=jp_family(), size=10)
        self._f_zh = tkfont.Font(family=zh_family(), size=9)

    def show_wordbook(self) -> None:
        self._page = "book"
        self._render_book(self.search_var.get())
        self.book.place(x=0, y=0, relwidth=1, relheight=1)
        self.book.lift()
        self.search_entry.focus_set()

    def _schedule_search(self) -> None:
        if self._search_job is not None:
            self.root.after_cancel(self._search_job)
        self._search_job = self.root.after(150, lambda: self._render_book(self.search_var.get()))

    def _book_yview(self, *args) -> None:
        self.book_canvas.yview(*args)
        self._draw_visible()

    def _on_wheel(self, event: tk.Event) -> None:
        if self._page != "book":
            return
        self.book_canvas.yview_scroll(int(-event.delta / 120), "units")
        self._draw_visible()

    def _render_book(self, query: str) -> None:
        self._search_job = None
        text = query.strip().lower()
        if text:
            matched = [
                w
                for w in self.words
                if text in w.written.lower() or text in w.kana or text in w.meaning.lower()
            ]
        else:
            matched = list(self.words)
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
        key = (width, total, first, last)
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
        y = index * self.ROW_H

        canvas.create_rectangle(
            6, y + 2, width - 6, y + self.ROW_H - 2,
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
                    center, y + 8, text=reading, font=self._f_ruby,
                    fill=MUTED, anchor="n", tags="row",
                )
            canvas.create_text(
                center, y + 20, text=text, font=self._f_base,
                fill=INK, anchor="n", tags="row",
            )
            x += token

        canvas.create_text(
            176, y + 26, text=word.meaning, font=self._f_mean,
            fill=INK, anchor="w", tags="row",
        )
        wrap_width = max(width - 300, 160)
        canvas.create_text(
            286, y + 12, text=word.ex_jp, font=self._f_jp,
            fill="#4b5563", anchor="nw", width=wrap_width, tags="row",
        )
        canvas.create_text(
            286, y + 33, text=word.ex_zh, font=self._f_zh,
            fill=MUTED, anchor="nw", width=wrap_width, tags="row",
        )

    # ---------- 匯出 ----------

    def open_export_menu(self) -> None:
        menu = tk.Menu(self.root, tearoff=0, font=(zh_family(), 10))
        menu.add_command(label="匯出 Anki 用 CSV", command=self.export_anki)
        menu.add_command(label="匯出學習記錄 CSV", command=self.export_full)
        menu.add_separator()
        menu.add_command(label="產生單字簿（HTML）", command=self.export_workbook)
        button = self.export_button
        menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() - 6)

    def export_anki(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="匯出 Anki 用 CSV",
            defaultextension=".csv",
            initialfile="kotoba_n5_anki.csv",
            filetypes=[("CSV 檔案", "*.csv")],
        )
        if not path:
            return
        with open(path, "w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            for word in self.words:
                # 第一欄用 Anki 的振假名語法 漢字[かんじ]，貼進卡片會直接顯示假名
                writer.writerow([word.display, word.kana, word.meaning])
        messagebox.showinfo(
            "匯出完成", f"{len(self.words)} 個詞已寫入\n{path}", parent=self.root
        )

    def export_full(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="匯出學習記錄 CSV",
            defaultextension=".csv",
            initialfile="kotoba_n5_progress.csv",
            filetypes=[("CSV 檔案", "*.csv")],
        )
        if not path:
            return
        with open(path, "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                ["id", "日文", "假名", "中文", "詞性", "出現次數", "答對次數", "正確率", "box", "下次複習"]
            )
            for word in self.words:
                record = self.prog["words"].get(word.id, {})
                seen = int(record.get("seen", 0))
                correct = int(record.get("correct", 0))
                rate = f"{round(correct / seen * 100)}%" if seen else ""
                writer.writerow(
                    [
                        word.id, word.written, word.kana, word.meaning, word.pos,
                        seen, correct, rate, record.get("box", 0), record.get("due", ""),
                    ]
                )
        messagebox.showinfo("匯出完成", f"學習記錄已寫入\n{path}", parent=self.root)

    POS_ORDER = (
        "名詞", "動詞", "い形容詞", "な形容詞", "副詞",
        "接續詞", "代名詞", "疑問詞", "連體詞", "數量詞",
    )

    def export_workbook(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="產生單字簿",
            defaultextension=".html",
            initialfile=f"kotoba_{self.level['id']}_workbook.html",
            filetypes=[("HTML 檔案", "*.html")],
        )
        if not path:
            return
        Path(path).write_text(self._workbook_html(), encoding="utf-8")
        messagebox.showinfo(
            "單字簿已產生", f"{len(self.words)} 個詞\n{path}", parent=self.root
        )
        try:
            os.startfile(path)
        except OSError:
            pass

    def _workbook_html(self) -> str:
        order = {pos: i for i, pos in enumerate(self.POS_ORDER)}
        groups: dict[str, list] = {}
        for word in self.words:
            groups.setdefault(word.pos, []).append(word)

        blocks = []
        for pos in sorted(groups, key=lambda p: order.get(p, 99)):
            items = sorted(groups[pos], key=lambda w: w.kana)
            blocks.append(f'<h2>{escape(pos)}<span>{len(items)} 詞</span></h2>')
            for word in items:
                ruby = "".join(
                    f"<ruby>{escape(t)}<rt>{escape(r)}</rt></ruby>" if r else escape(t)
                    for t, r in word.segments
                )
                example = (
                    f'<div class="ex">{escape(word.ex_jp)}<br><i>{escape(word.ex_zh)}</i></div>'
                    if word.ex_jp
                    else ""
                )
                blocks.append(
                    f'<div class="row"><div class="w">{ruby}</div>'
                    f'<div class="m">{escape(word.meaning)}</div>'
                    f'<div class="k">{escape(word.kana)}</div>{example}</div>'
                )

        body = "".join(blocks)
        level_name = escape(self.level["name"])
        total = len(self.words)
        today = stats.today_key()
        return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<title>ことば道場 單字簿 {level_name}</title>
<style>
  body {{ font-family: "Yu Gothic UI", "Microsoft JhengHei", sans-serif;
         max-width: 940px; margin: 36px auto; padding: 0 20px; color: #1f2328; }}
  h1 {{ font-size: 26px; margin: 0 0 4px; }}
  .sub {{ color: #8a9199; font-size: 12px; margin-bottom: 26px; }}
  h2 {{ font-size: 15px; margin: 30px 0 8px; padding-bottom: 5px;
        border-bottom: 2px solid #1f2328; }}
  h2 span {{ float: right; font-size: 11px; color: #8a9199; font-weight: normal; }}
  .row {{ display: grid; grid-template-columns: 190px 110px 1fr; gap: 10px;
          padding: 7px 0; border-bottom: 1px solid #eee; break-inside: avoid;
          align-items: baseline; }}
  .w {{ font-size: 20px; }}
  rt {{ font-size: 10px; color: #6b7280; }}
  .m {{ font-size: 14px; }}
  .k {{ font-size: 11px; color: #8a9199; }}
  .ex {{ grid-column: 1 / -1; font-size: 12px; color: #6b7280; padding-left: 2px; }}
  .ex i {{ color: #9aa1a9; }}
  @media print {{ body {{ margin: 0; max-width: none; }} }}
</style>
</head>
<body>
<h1>ことば道場　單字簿</h1>
<div class="sub">{level_name} · 共 {total} 詞 · 產生於 {today}</div>
{body}
</body>
</html>
"""

    # ---------- 輔助 ----------

    def _record(self, word, correct: bool) -> str | None:
        self.prog["answered"] += 1
        self.prog["correct"] += 1 if correct else 0
        entry = self.prog["words"].setdefault(word.id, {"seen": 0, "correct": 0, "box": 0})
        entry["seen"] += 1
        entry["correct"] += 1 if correct else 0
        srs.schedule(entry, correct)
        stats.record(self.prog)

        wrong = self.prog["wrong"]
        if not correct:
            if word.id not in wrong:
                wrong.append(word.id)
        elif self.mode == "wrong" and word.id in wrong:
            # 錯題重做答對就移出錯題本
            wrong.remove(word.id)

        progress.save(self.progress_path, self.prog)
        self._paint_modes()
        self._update_stats()
        return srs.interval_label(entry) if (correct and self.mode == "review") else None

    def _update_stats(self) -> None:
        answered = self.prog["answered"]
        correct = self.prog["correct"]
        rate = f"{round(correct / answered * 100)}%" if answered else "—"
        self.stats.configure(
            text=f"第 {self.index} 題   正確率 {rate}（{correct}/{answered}）"
        )
        self._update_daily()

    def _update_daily(self) -> None:
        today = stats.today_count(self.prog)
        goal = stats.goal(self.prog)
        self.today_label.configure(text=f"今日 {today} / {goal}")

        width = 140
        ratio = 0.0 if goal <= 0 else min(today / goal, 1.0)
        self.bar.delete("all")
        if ratio > 0:
            self.bar.create_rectangle(0, 0, int(width * ratio), 8, fill=ACCENT, outline="")

        self.streak_label.configure(text=f"連續 {stats.streak(self.prog)} 天")
        due = len(self._review_ids())
        self.due_label.configure(text=f"待複習 {due}" if due else "")

    def cycle_goal(self, _event=None) -> None:
        self.prog["goal"] = stats.cycle_goal(self.prog)
        progress.save(self.progress_path, self.prog)
        self._update_daily()

    def _on_key(self, event: tk.Event) -> str | None:
        key = event.keysym
        if self._page == "book":
            if key == "Escape":
                self.show_home()
                return "break"
            return None
        if self._page != "quiz":
            # 在首頁時不要讓 1–4 / Enter 動到看不見的題目
            return None
        if key in ("1", "2", "3", "4") and not self.locked:
            index = int(key) - 1
            if index < len(self.option_buttons):
                self.choose(index)
            return "break"
        if key in ("Return", "KP_Enter", "space"):
            if self.locked:
                self.next_question()
            return "break"
        return None
