"""答題頁：選擇題、打字、挖空、聽寫，以及例句朗讀。"""

from __future__ import annotations

import tkinter as tk
from datetime import datetime
from tkinter import messagebox
from types import SimpleNamespace
from typing import TYPE_CHECKING

from . import audio, stats
from .theme import CARD, INK, MUTED, NG_BG, NG_FG, OK_BG, OK_FG, TYPED_MODES
from .ruby import jp_family, zh_family
from .typing import accepts, cloze_prompt

if TYPE_CHECKING:
    from .ui import App


class QuizMixin:
    # ---------- 出題 ----------

    def next_question(self) -> None:  # type: ignore[name-defined]
        self: "App"
        if self.mode in TYPED_MODES:
            if self.mode == "dictation":
                self._start_dictation()
            else:
                self._start_typed()
            return

        self.input_frame.pack_forget()
        if not self.options_frame.winfo_ismapped():
            self.options_frame.pack(fill="x", pady=(10, 0))
        # 還原題目區高度（文章題會臨時加高）
        self.stage.configure(height=112)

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
        elif self.mode == "cloze_choice":
            self.question = self.factory.next("cloze_choice")
        elif self.mode == "grammar":
            item = self.grammar_quiz.next()
            if item is None:
                self._show_empty("grammar")
                return
            options, answer_index = self.grammar_quiz.shuffle_options(item)
            word = SimpleNamespace(
                id="", segments=(), kana=item.pattern, meaning=item.meaning,
                ex_jp=item.explanation, ex_zh="",
            )
            self.question = SimpleNamespace(
                direction="grammar", word=word, options=options,
                answer_index=answer_index, answer_text=options[answer_index],
                prompt=item.sentence, grammar=item,
            )
        else:
            self.question = self.factory.next(None if self.mode == "mixed" else self.mode)

        self.locked = False
        self.index += 1

        q = self.question
        self.zh_text.configure(font=(zh_family(), 32))
        if q.direction == "grammar":
            item = q.grammar
            self.ruby_big.pack_forget()
            if item.kind == "order":
                self.hint.configure(
                    text=f"排成正確句子，★ 該填哪個？　{item.meaning}"
                )
                self.zh_text.configure(text="＿＿　＿＿　★　＿＿", font=(jp_family(), 30))
            elif item.kind == "passage":
                self.hint.configure(text="讀短文，選出 ★ 該填的詞")
                self.stage.configure(height=300)
                self.zh_text.configure(
                    text=item.sentence, font=(jp_family(), 16), wraplength=900,
                    justify="left",
                )
            else:
                self.hint.configure(text="選擇正確的詞填入（JLPT 文法）")
                self.zh_text.configure(text=item.sentence, font=(jp_family(), 22))
            self.zh_text.pack(fill="both", expand=True)
        elif q.direction == "cloze_choice":
            self.hint.configure(text="选出填入空格的词（JLPT 文法填空）")
            self.ruby_big.pack_forget()
            self.zh_text.configure(text=q.prompt, font=(jp_family(), 22))
            self.zh_text.pack(fill="both", expand=True)
        elif q.direction == "jp2zh":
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
        self.speak_button.pack_forget()
        self.replay_button.pack_forget()
        self.feedback.configure(text="選擇 1 – 4 作答，Enter 進入下一題", fg=MUTED)

        option_font = (zh_family(), 16) if q.direction in ("jp2zh",) else (jp_family(), 16)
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
        elif mode == "grammar":
            self.hint.configure(text="文法題庫")
            title, note = "這個級別沒有文法題目", "目前提供 N5 文法題庫"
        else:
            self.hint.configure(text="錯題本")
            title, note = "目前沒有錯題", "先去做幾題，答錯的題目會自動收進來"
        self.ruby_big.pack_forget()
        self.ruby_small.pack_forget()
        self.speak_button.pack_forget()
        self.replay_button.pack_forget()
        self.meta.configure(text="")
        self.example.configure(text="")
        self.zh_text.configure(text=title, font=(zh_family(), 20))
        self.zh_text.pack(fill="both", expand=True)
        for button in self.option_buttons:
            button.configure(text="—", bg=CARD, state="disabled", font=(zh_family(), 16))
        self.feedback.configure(text=note, fg=MUTED)
        self._update_stats()

    def skip_current(self) -> None:
        """跳過：把目前的詞標為不認識，直接加入錯題本並換下一題。"""
        if self.question is None:
            return
        word = self.question.word
        wrong = self.prog.setdefault("wrong", [])
        if word.id not in wrong:
            wrong.append(word.id)
        record = self.prog["words"].setdefault(
            word.id, {"seen": 0, "correct": 0, "box": 0}
        )
        record["box"] = 0
        record["due"] = datetime.now().isoformat(timespec="seconds")
        self._mark_dirty()
        self._paint_modes()
        self._update_stats()
        self.feedback.configure(text=f"已將「{word.written}」加入錯題本", fg=MUTED)
        self.next_question()

    def choose(self, index: int) -> None:
        if self.locked or self.question is None or self.mode in TYPED_MODES:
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

    # ---------- 打字 / 挖空 / 聽寫 ----------

    def _on_entry_return(self, _event=None) -> str:
        # 已作答 → Enter 換下一題；未作答 → Enter 送出答案
        if self.locked:
            self.next_question()
        else:
            self.submit_typed()
        return "break"

    def submit_typed(self) -> None:
        if self.locked or self.question is None:
            return
        if self.mode not in TYPED_MODES:
            return
        if not self.answer_var.get().strip():
            self.feedback.configure(text="請先輸入答案再按 Enter", fg=MUTED)
            return
        correct = accepts(self.answer_var.get(), self.question.word)
        self._finish(correct, self.question.word.kana)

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
        self.replay_button.pack_forget()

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

    def _start_dictation(self) -> None:
        ids = self._audio_ids()
        if not ids:
            messagebox.showinfo(
                "聽寫模式",
                "這個級別還沒有語音檔。\n請先下載並解壓語音包到 data/" + self.level["dir"] + "/audio/。",
                parent=self.root,
            )
            self.show_home()
            return

        word = self.factory.pick_word(only_ids=ids)
        self.question = SimpleNamespace(
            word=word, direction="dictation", options=(), answer_index=-1,
            answer_text=word.kana,
        )
        self.locked = False
        self.index += 1

        self.ruby_big.pack_forget()
        self.ruby_small.pack_forget()
        self.meta.configure(text="")
        self.example.configure(text="")
        self.speak_button.pack_forget()
        self.hint.configure(text="聽聲音，打出你聽到的日文（假名或漢字）")
        self.zh_text.configure(text="🔊", font=(zh_family(), 46))
        self.zh_text.pack(fill="both", expand=True)

        self.options_frame.pack_forget()
        self.replay_button.pack(side="left", padx=(0, 10), before=self.answer_entry)
        self.input_frame.pack(fill="x", pady=(10, 0), before=self.feedback)
        self.answer_var.set("")
        self.answer_entry.focus_set()
        self.feedback.configure(text="按「重聽」可再聽一次，輸入後按 Enter", fg=MUTED)
        self._update_stats()
        self.replay_audio()

    def _audio_ids(self) -> set[str]:
        """目前有單字音檔的詞 id。"""
        base = self.data_dir / self.level["dir"] / "audio"
        if not base.exists():
            return set()
        return {
            path.stem
            for path in base.glob("*.mp3")
            if not path.stem.endswith("_ex")
        }

    # ---------- 回答後 ----------

    def _finish(self, correct: bool, answer_text: str) -> None:
        self.locked = True
        q = self.question

        # 文法題：只顯示語法點與解說，不記單字進度
        if getattr(q, "grammar", None) is not None:
            item = q.grammar
            self.ruby_small.pack_forget()
            self.meta.configure(text=f"{item.pattern}　·　{item.meaning}")
            self.example.configure(text=item.explanation)
            self.speak_button.pack_forget()
            self.speak_word_button.pack_forget()
            self.replay_button.pack_forget()
            if correct:
                self.feedback.configure(text=f"正確　{item.pattern}", fg=OK_FG)
            else:
                self.feedback.configure(
                    text=f"錯了，正確答案是「{answer_text}」", fg=NG_FG
                )
            return

        self.ruby_small.show(q.word.segments)
        self.meta.configure(text=f"{q.word.kana}   ·   {q.word.meaning}")
        if q.word.ex_jp:
            self.example.configure(text=f"{q.word.ex_jp}   {q.word.ex_zh}")
        else:
            self.example.configure(text="")

        # 讀生字：只要有單字音檔就顯示
        if self._audio_path(q.word, False):
            self.speak_word_button.pack()
        else:
            self.speak_word_button.pack_forget()

        # 讀例句：要有例句音檔才顯示
        if self._audio_path(q.word, True):
            self.speak_button.pack()
        else:
            self.speak_button.pack_forget()

        # 聽寫模式保留「重聽」按鈕，其他模式才收起
        if self.mode == "dictation":
            self.replay_button.pack(side="left", padx=(0, 10), before=self.answer_entry)
        else:
            self.replay_button.pack_forget()

        has_ruby = any(reading for _text, reading in q.word.segments)
        show_small = has_ruby and (q.direction == "zh2jp" or self.mode in TYPED_MODES)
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

        # 答完自動朗讀（可分別開關生字／例句）
        if self.prog.get("auto_read_word"):
            target = self._audio_path(q.word, False)
            if target is not None:
                audio.play(target, rate=self.prog.get("rate", 1.0))
        if self.prog.get("auto_read") and q.word.ex_jp:
            target = self._audio_path(q.word, True)
            if target is not None:
                audio.play(target, rate=self.prog.get("rate", 1.0))

    # ---------- 語音 ----------

    def _audio_path(self, word, example: bool = False):
        """回傳對應的音檔路徑；沒有就 None。"""
        base = self.data_dir / self.level["dir"] / "audio"
        name = f"{word.id}_ex.mp3" if example else f"{word.id}.mp3"
        path = base / name
        return path if path.exists() else None

    def speak_word(self) -> None:
        """只朗讀生字，不讀例句。"""
        if self.question is None:
            return
        target = self._audio_path(self.question.word, False)
        if target is not None:
            audio.play(target, rate=self.prog.get("rate", 1.0))

    def speak_example(self) -> None:
        if self.question is None:
            return
        word = self.question.word
        target = self._audio_path(word, True) or self._audio_path(word, False)
        if target is not None:
            audio.play(target, rate=self.prog.get("rate", 1.0))

    def replay_audio(self) -> None:
        """重聽：聽寫模式播單字，其他模式優先播例句。"""
        if self.question is None:
            return
        word = self.question.word
        if self.mode == "dictation":
            target = self._audio_path(word, False)
        else:
            target = self._audio_path(word, True) or self._audio_path(word, False)
        if target is not None:
            audio.play(target, rate=self.prog.get("rate", 1.0))

    # ---------- 回報 ----------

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
