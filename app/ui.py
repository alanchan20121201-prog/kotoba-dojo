"""主介面：組合首頁、答題頁、單字簿，並管理進度與資料。"""

from __future__ import annotations

import csv
import sys
import tkinter as tk
import zipfile
from pathlib import Path
from tkinter import filedialog, messagebox

from . import backup, importer, progress, srs, stats
from .grammar import GrammarQuiz, load_bank
from .quiz import QuestionFactory
from .ruby import RubyCanvas, jp_family, zh_family
from .theme import (
    ACCENT, ACCENT_DARK, BG, CARD, INK, LINE, MODES, MUTED,
)
from .words import load_levels, load_words
from .ui_book import BookMixin
from .ui_home import HomeMixin
from .ui_quiz import QuizMixin

if getattr(sys, "frozen", False):
    # 打包後：詞表就放在 exe 旁邊，方便使用者直接改 JSON
    BASE = Path(sys.executable).resolve().parent
else:
    BASE = Path(__file__).resolve().parent.parent


class App(HomeMixin, QuizMixin, BookMixin):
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
        self.grammar_quiz = self._load_grammar()
        self.progress_path = self._progress_path()
        self.prog = progress.load(self.progress_path)
        self.prog.setdefault("auto_read", False)
        self.prog.setdefault("rate", 1.0)
        self.prog.setdefault("auto_read_word", False)

        self._page = "home"
        self.mode = "mixed"
        self.question = None
        self.locked = True
        self.index = 0
        self._save_job = None
        self._dirty = False
        self._search_job = None  # 單字簿為懶建立，先給初始值

        self._build()
        self._bind_keys()
        self._fit_window()
        self.show_home()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- 路徑與級別 ----------

    def _load_grammar(self):
        """載入目前級別的文法題庫；找不到就回傳 None。"""
        path = self.data_dir / "grammar" / f"{self.level['id']}.json"
        if not path.exists():
            return None
        try:
            return GrammarQuiz(load_bank(path))
        except (OSError, ValueError):
            return None

    def start_grammar(self) -> None:
        """進入文法題庫練習。"""
        if self.grammar_quiz is None:
            messagebox.showinfo(
                "文法題庫",
                "這個級別還沒有文法題庫。\n目前提供 N5。",
                parent=self.root,
            )
            return
        self.start_mode("grammar")

    def _words_path(self) -> Path:
        return self.data_dir / self.level["dir"] / "words.json"

    def _progress_path(self) -> Path:
        return self.data_dir / self.level["dir"] / "progress.json"

    def switch_level(self, level_id: str) -> None:
        level = next((l for l in self.levels if l["id"] == level_id), None)
        if level is None or level_id == self.level["id"]:
            return
        self._flush_progress()
        self.level = level
        try:
            self.words = load_words(self._words_path())
        except Exception as exc:
            messagebox.showerror("詞表載入失敗", str(exc), parent=self.root)
            return
        self.factory = QuestionFactory(self.words)
        self.grammar_quiz = self._load_grammar()
        self.progress_path = self._progress_path()
        self.prog = progress.load(self.progress_path)
        self.prog.setdefault("auto_read", False)
        self.prog.setdefault("rate", 1.0)
        self.prog.setdefault("auto_read_word", False)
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

    def _review_ids(self) -> list[str]:
        """到期且仍在詞表裡的詞。"""
        known = {w.id for w in self.words}
        return [i for i in srs.due_ids(self.prog) if i in known]

    # ---------- 進度寫檔 ----------

    def _mark_dirty(self) -> None:
        self._dirty = True
        if self._save_job is None:
            self._save_job = self.root.after(500, self._flush_progress)

    def _flush_progress(self) -> None:
        if self._save_job is not None:
            self.root.after_cancel(self._save_job)
            self._save_job = None
        if self._dirty:
            progress.save(self.progress_path, self.prog)
            self._dirty = False

    def _on_close(self) -> None:
        self._flush_progress()
        self.root.destroy()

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
                mode_row, text=text, font=(zh_family(), 10),
                command=lambda k=key: self.set_mode(k),
                relief="flat", bd=0, padx=8, pady=4, cursor="hand2", takefocus=0,
                highlightthickness=0,
            )
            button.pack(side="left", padx=(0, 5))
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

        self.due_label = tk.Label(strip, text="", font=(zh_family(), 10), bg=BG, fg=MUTED)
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
        self.reveal = tk.Frame(inner, bg=CARD, height=140)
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
        speak_row = tk.Frame(box, bg=CARD)
        speak_row.pack(pady=(6, 0))
        self.speak_word_button = tk.Button(
            speak_row, text="🔊 讀生字", font=(zh_family(), 10, "bold"),
            bg="#eef2ff", fg=ACCENT, activebackground="#dfe8ff", activeforeground=ACCENT,
            relief="flat", bd=0, padx=16, pady=6, cursor="hand2", takefocus=0,
            command=self.speak_word,
        )
        self.speak_word_button.pack(side="left", padx=(0, 8))
        self.speak_button = tk.Button(
            speak_row, text="🔊 讀例句", font=(zh_family(), 10, "bold"),
            bg="#eef2ff", fg=ACCENT, activebackground="#dfe8ff", activeforeground=ACCENT,
            relief="flat", bd=0, padx=16, pady=6, cursor="hand2", takefocus=0,
            command=self.speak_example,
        )
        self.speak_button.pack(side="left")

        self.options_frame = tk.Frame(outer, bg=BG)
        self.options_frame.pack(fill="x", pady=(10, 0))

        self.option_buttons: list[tk.Button] = []
        for i in range(4):
            button = tk.Button(
                self.options_frame, text="", anchor="w", font=(zh_family(), 16),
                bg=CARD, fg=INK, activebackground="#eef2ff", activeforeground=INK,
                disabledforeground=MUTED, relief="flat", bd=0, padx=22, pady=8,
                cursor="hand2", takefocus=0, highlightthickness=1,
                highlightbackground=LINE, highlightcolor=LINE,
                command=lambda i=i: self.choose(i),
            )
            button.pack(fill="x", pady=3)
            self.option_buttons.append(button)

        self.input_frame = tk.Frame(outer, bg=BG)
        self.replay_button = tk.Button(
            self.input_frame, text="重聽", font=(zh_family(), 11), bg=CARD, fg=ACCENT,
            activebackground="#eef2ff", activeforeground=ACCENT, relief="flat", bd=0,
            padx=12, pady=9, cursor="hand2", takefocus=0, highlightthickness=1,
            highlightbackground=LINE, command=self.replay_audio,
        )
        self.answer_var = tk.StringVar()
        self.answer_entry = tk.Entry(
            self.input_frame, textvariable=self.answer_var, font=(jp_family(), 20),
            bg=CARD, fg=INK, relief="flat", bd=0, highlightthickness=1,
            highlightbackground=LINE, highlightcolor=ACCENT, insertbackground=INK,
            justify="center",
        )
        self.answer_entry.pack(side="left", fill="x", expand=True, ipady=10)
        self.answer_entry.bind("<Return>", self._on_entry_return)
        self.confirm_button = tk.Button(
            self.input_frame, text="確認  Enter", font=(zh_family(), 11, "bold"),
            bg=ACCENT, fg="white", activebackground=ACCENT_DARK, activeforeground="white",
            relief="flat", bd=0, padx=18, pady=9, cursor="hand2", takefocus=0,
            command=self._on_confirm,
        )
        self.confirm_button.pack(side="left", padx=(10, 0))

        self.feedback = tk.Label(
            outer, text="", font=(zh_family(), 12, "bold"), bg=BG, fg=MUTED, anchor="w"
        )
        self.feedback.pack(fill="x", pady=(6, 0))

        # 底部：主要動作單獨一列，次要動作收進「更多」選單
        primary_row = tk.Frame(outer, bg=BG)
        primary_row.pack(fill="x", pady=(8, 0))
        self.stats = tk.Label(
            primary_row, text="", font=(zh_family(), 10), bg=BG, fg=MUTED, anchor="w"
        )
        self.stats.pack(side="left")
        self.next_button = tk.Button(
            primary_row, text="下一題  Enter", font=(zh_family(), 12, "bold"),
            bg=ACCENT, fg="white", activebackground=ACCENT_DARK, activeforeground="white",
            relief="flat", bd=0, padx=24, pady=9, cursor="hand2", takefocus=0,
            command=self.next_question,
        )
        self.next_button.pack(side="right")

        tools_row = tk.Frame(outer, bg=BG)
        tools_row.pack(fill="x", pady=(6, 0))

        def tool(text, command):
            tk.Button(
                tools_row, text=text, font=(zh_family(), 10), bg=CARD, fg=INK,
                activebackground="#eef2ff", activeforeground=INK,
                relief="flat", bd=0, padx=12, pady=6, cursor="hand2", takefocus=0,
                highlightthickness=1, highlightbackground=LINE, command=command,
            ).pack(side="left", padx=(0, 6))

        tool("不認識／跳過", self.skip_current)
        tool("首頁  Esc", self.show_home)
        self.auto_button = tk.Button(
            tools_row, text="", font=(zh_family(), 10), bg=CARD, fg=INK,
            activebackground="#eef2ff", activeforeground=INK,
            relief="flat", bd=0, padx=12, pady=6, cursor="hand2", takefocus=0,
            highlightthickness=1, highlightbackground=LINE,
            command=self.toggle_auto_read,
        )
        self.auto_button.pack(side="left", padx=(0, 6))
        self.auto_word_button = tk.Button(
            tools_row, text="", font=(zh_family(), 10), bg=CARD, fg=INK,
            activebackground="#eef2ff", activeforeground=INK,
            relief="flat", bd=0, padx=12, pady=6, cursor="hand2", takefocus=0,
            highlightthickness=1, highlightbackground=LINE,
            command=self.toggle_auto_word,
        )
        self.auto_word_button.pack(side="left", padx=(0, 6))
        self.speed_button = tk.Button(
            tools_row, text="", font=(zh_family(), 10), bg=CARD, fg=INK,
            activebackground="#eef2ff", activeforeground=INK,
            relief="flat", bd=0, padx=12, pady=6, cursor="hand2", takefocus=0,
            highlightthickness=1, highlightbackground=LINE,
            command=self.open_settings_panel,
        )
        self.speed_button.pack(side="left", padx=(0, 6))
        tool("更多", self.open_more_menu)
        self._update_auto_button()
        self._update_speed_button()

        self._update_stats()
        self._build_home()
        # 單字簿改為首次開啟時才建立，加快啟動

    def _on_confirm(self) -> None:
        """確認鍵：未作答就送出，已作答就換下一題。"""
        if self.locked:
            self.next_question()
        else:
            self.submit_typed()

    def _update_auto_button(self) -> None:
        if hasattr(self, "auto_button"):
            self.auto_button.configure(
                text="自動讀例句：開" if self.prog.get("auto_read") else "自動讀例句：關"
            )
        if hasattr(self, "auto_word_button"):
            self.auto_word_button.configure(
                text="自動讀生字：開" if self.prog.get("auto_read_word") else "自動讀生字：關"
            )

    def toggle_auto_word(self) -> None:
        self.prog["auto_read_word"] = not bool(self.prog.get("auto_read_word"))
        self._mark_dirty()
        self._update_auto_button()

    def _update_speed_button(self) -> None:
        if hasattr(self, "speed_button"):
            rate = float(self.prog.get("rate", 1.0))
            self.speed_button.configure(text=f"語速 {rate:.2f}x")

    def open_settings_panel(self) -> None:
        """設定面板：朗讀生字／例句開關、語速滑桿、試聽。"""
        rate = float(self.prog.get("rate", 1.0))
        win = tk.Toplevel(self.root)
        win.title("設定")
        win.transient(self.root)
        win.resizable(False, False)
        win.configure(bg=BG)
        frame = tk.Frame(win, bg=BG, padx=26, pady=20)
        frame.pack()

        tk.Label(
            frame, text="語音設定", font=(zh_family(), 15, "bold"), bg=BG, fg=INK
        ).pack(anchor="w")

        # ---- 朗讀開關 ----
        word_var = tk.BooleanVar(value=bool(self.prog.get("auto_read_word")))
        ex_var = tk.BooleanVar(value=bool(self.prog.get("auto_read")))

        def make_check(text: str, var: tk.BooleanVar, key: str):
            def toggle() -> None:
                self.prog[key] = bool(var.get())
                self._mark_dirty()
                self._update_auto_button()
                self._update_level_texts()

            return tk.Checkbutton(
                frame, text=text, variable=var, command=toggle,
                font=(zh_family(), 11), bg=BG, fg=INK, activebackground=BG,
                activeforeground=INK, selectcolor=CARD, anchor="w",
                highlightthickness=0, bd=0, cursor="hand2",
            )

        make_check("答完自動朗讀生字", word_var, "auto_read_word").pack(
            fill="x", pady=(10, 0)
        )
        make_check("答完自動朗讀例句", ex_var, "auto_read").pack(fill="x", pady=(4, 0))

        tk.Frame(frame, bg=LINE, height=1).pack(fill="x", pady=(14, 0))

        # ---- 語速 ----
        tk.Label(
            frame, text="語速", font=(zh_family(), 11, "bold"), bg=BG, fg=MUTED
        ).pack(anchor="w", pady=(12, 0))

        value = tk.DoubleVar(value=rate)
        label = tk.Label(
            frame, text=f"{rate:.2f}x", font=(zh_family(), 14, "bold"),
            bg=BG, fg=ACCENT,
        )
        label.pack(anchor="w")

        def on_change(_event=None) -> None:
            value.set(round(float(value.get()), 2))
            label.configure(text=f"{value.get():.2f}x")

        slider = tk.Scale(
            frame, from_=0.5, to=1.5, resolution=0.05, orient="horizontal",
            variable=value, command=on_change, length=280,
            bg=BG, fg=INK, activebackground=ACCENT, highlightthickness=0,
            font=(zh_family(), 10),
        )
        slider.pack(pady=(8, 0))

        def apply(close: bool = False) -> None:
            self.prog["rate"] = round(float(value.get()), 2)
            self._mark_dirty()
            self._update_speed_button()
            if close:
                win.destroy()

        btn_frame = tk.Frame(frame, bg=BG)
        btn_frame.pack(fill="x", pady=(14, 0))
        tk.Button(
            btn_frame, text="試聽", font=(zh_family(), 10), bg=CARD, fg=INK,
            relief="flat", bd=0, padx=14, pady=6, cursor="hand2",
            highlightthickness=1, highlightbackground=LINE,
            command=lambda: self.preview_sound(float(value.get())),
        ).pack(side="left")
        tk.Button(
            btn_frame, text="完成", font=(zh_family(), 10, "bold"),
            bg=ACCENT, fg="white", relief="flat", bd=0, padx=20, pady=6,
            cursor="hand2", command=lambda: apply(True),
        ).pack(side="right")

    def preview_sound(self, rate: float) -> None:
        """用目前詞或任意測試音檔試聽語速。"""
        word = None
        if getattr(self, "question", None) is not None:
            word = self.question.word
        if word is None and self.words:
            word = self.words[0]
        target = self._audio_path(word, False) if word else None
        if target is None:
            messagebox.showinfo("試聽", "沒有可用的語音檔", parent=self.root)
            return
        from . import audio

        audio.play(target, rate=rate)

    def open_more_menu(self) -> None:
        menu = tk.Menu(self.root, tearoff=0, font=(zh_family(), 10))
        menu.add_command(label="資料管理", command=self.open_data_menu)
        menu.add_command(label="問題回報", command=self.report_issue)
        menu.add_separator()
        menu.add_command(label="重置統計", command=self.reset_stats)
        menu.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())

    def _fit_window(self) -> None:
        """依內容實際所需尺寸撐開視窗，相容 100%／125%／150% 系統縮放。"""
        self.root.update_idletasks()
        if getattr(sys, "frozen", False):
            # 打包版：Windows 會把邏輯尺寸縮放約 0.815，
            # 首頁內容約 940px 高，需 1180 邏輯才完整可見。
            width = max(1120, self.root.winfo_reqwidth())
            height = max(1140, self.root.winfo_reqheight())
        else:
            width = max(1000, self.root.winfo_reqwidth())
            height = max(900, self.root.winfo_reqheight())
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

    def _bind_keys(self) -> None:
        self.root.bind("<Key>", self._on_key)

    def set_mode(self, mode: str) -> None:
        if mode == self.mode:
            return
        self.mode = mode
        self._paint_modes()
        self.next_question()

    # ---------- 資料管理 ----------

    def open_data_menu(self) -> None:
        menu = tk.Menu(self.root, tearoff=0, font=(zh_family(), 10))
        menu.add_command(label="匯出 Anki 用 CSV", command=self.export_anki)
        menu.add_separator()
        menu.add_command(label="匯入自訂詞表…", command=self.import_custom)
        menu.add_separator()
        menu.add_command(label="備份進度…", command=self.backup_progress)
        menu.add_command(label="還原進度…", command=self.restore_progress)
        menu.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())

    def export_anki(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self.root, title="匯出 Anki 用 CSV",
            defaultextension=".csv", initialfile=f"kotoba_{self.level['id']}_anki.csv",
            filetypes=[("CSV 檔案", "*.csv")],
        )
        if not path:
            return
        with open(path, "w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            for word in self.words:
                writer.writerow([word.display, word.kana, word.meaning])
        messagebox.showinfo("匯出完成", f"{len(self.words)} 個詞已寫入\n{path}", parent=self.root)

    def import_custom(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.root, title="選擇自訂詞表",
            filetypes=[("詞表檔", "*.json *.csv *.txt"), ("所有檔案", "*.*")],
        )
        if not path:
            return
        try:
            text = Path(path).read_text(encoding="utf-8")
            words, examples = importer.parse_text(text, Path(path).suffix)
            importer.install(self.data_dir, words, examples)
        except (OSError, ValueError) as exc:
            messagebox.showerror("匯入失敗", str(exc), parent=self.root)
            return

        self.levels = load_levels(self.data_dir)
        self._rebuild_level_buttons()
        self.switch_level("custom")
        messagebox.showinfo("匯入完成", f"已匯入 {len(words)} 詞並切換到自訂詞表", parent=self.root)

    def _rebuild_level_buttons(self) -> None:
        parent = getattr(self, "level_button_parent", None)
        if parent is None:
            return
        for button in self.level_buttons.values():
            button.destroy()
        self.level_buttons = {}
        for level in reversed(self.levels):
            button = tk.Button(
                parent, text=level["name"], font=(zh_family(), 11),
                bg=BG, fg=MUTED, activebackground=BG, activeforeground=INK,
                relief="flat", bd=0, padx=10, pady=4, cursor="hand2", takefocus=0,
                highlightthickness=0,
                command=lambda lid=level["id"]: self.switch_level(lid),
            )
            button.pack(side="right", padx=(2, 0))
            self.level_buttons[level["id"]] = button
        self._paint_levels()

    def backup_progress(self) -> None:
        from datetime import datetime

        path = filedialog.asksaveasfilename(
            parent=self.root, title="備份學習進度", defaultextension=".zip",
            initialfile=f"kotoba_progress_{datetime.now():%Y%m%d}.zip",
            filetypes=[("ZIP 壓縮檔", "*.zip")],
        )
        if not path:
            return
        try:
            count = backup.backup(self.data_dir, path)
        except OSError as exc:
            messagebox.showerror("備份失敗", str(exc), parent=self.root)
            return
        messagebox.showinfo("備份完成", f"{count} 個級別的進度已寫入\n{path}", parent=self.root)

    def restore_progress(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.root, title="還原學習進度",
            filetypes=[("ZIP 壓縮檔", "*.zip"), ("所有檔案", "*.*")],
        )
        if not path:
            return
        try:
            names = backup.inspect(path)
            if not names:
                raise ValueError("壓縮檔裡沒有可用的進度資料")
            if not messagebox.askyesno(
                "還原進度", f"找到 {len(names)} 個級別的進度，確定覆蓋現在的紀錄？",
                parent=self.root,
            ):
                return
            self._flush_progress()
            count = backup.restore(self.data_dir, path, names)
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            messagebox.showerror("還原失敗", str(exc), parent=self.root)
            return

        self.prog = progress.load(self.progress_path)
        self.prog.setdefault("auto_read", False)
        self.prog.setdefault("rate", 1.0)
        self.prog.setdefault("auto_read_word", False)
        self._paint_modes()
        self._update_stats()
        self._update_auto_button()
        self._update_level_texts()
        if self._page == "book" and hasattr(self, "book_canvas"):
            self._render_book(self.search_var.get())
        messagebox.showinfo("還原完成", f"已還原 {count} 個級別的進度", parent=self.root)

    def reset_stats(self) -> None:
        if not messagebox.askyesno("重置統計", "清空累計答題紀錄？", parent=self.root):
            return
        self.prog = {
            "answered": 0, "correct": 0, "words": {}, "wrong": [],
            "daily": {}, "goal": 30,
            "auto_read": self.prog.get("auto_read", False),
            "auto_read_word": self.prog.get("auto_read_word", False),
            "rate": self.prog.get("rate", 1.0),
        }
        progress.save(self.progress_path, self.prog)
        self._dirty = False
        self.index = 0
        self._paint_modes()
        self._update_stats()
        self._update_auto_button()

    # ---------- 統計與快捷鍵 ----------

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
            wrong.remove(word.id)

        self._mark_dirty()
        self._paint_modes()
        self._update_stats()
        return srs.interval_label(entry) if (correct and self.mode == "review") else None

    def _update_stats(self) -> None:
        if self.mode == "grammar" and self.grammar_quiz is not None:
            total = len(self.grammar_quiz.questions)
            self.stats.configure(text=f"文法　第 {self.index} 題　·　題庫 {total} 題")
            self._update_daily()
            return
        answered = self.prog["answered"]
        correct = self.prog["correct"]
        rate = f"{round(correct / answered * 100)}%" if answered else "—"
        self.stats.configure(text=f"第 {self.index} 題   正確率 {rate}（{correct}/{answered}）")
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
        self._mark_dirty()
        self._update_daily()

    def _on_key(self, event: tk.Event) -> str | None:
        key = event.keysym
        if key == "Escape" and self._page in ("book", "quiz"):
            self.show_home()
            return "break"
        if self._page == "book":
            return None
        if self._page != "quiz":
            return None
        if key in ("1", "2", "3", "4") and not self.locked:
            index = int(key) - 1
            if index < len(self.option_buttons):
                self.choose(index)
            return "break"
        if key in ("Return", "KP_Enter", "space") and self.locked:
            self.next_question()
            return "break"
        return None
