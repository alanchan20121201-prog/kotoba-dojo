"""Ruby（振假名）渲染：假名居中压在汉字正上方。

tkinter 的 Label 做不到上下对齐，所以用 Canvas 逐个 token 排布：
    token 宽 = max(汉字宽, 假名宽)
    假名居中画在 token 上方，汉字画在下方
"""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont

_jp_cache: str | None = None
_zh_cache: str | None = None


def jp_family() -> str:
    global _jp_cache
    if _jp_cache is None:
        available = set(tkfont.families())
        for name in ("Yu Gothic UI", "Yu Gothic", "Meiryo UI", "Meiryo", "MS Gothic"):
            if name in available:
                _jp_cache = name
                break
        else:
            _jp_cache = "TkDefaultFont"
    return _jp_cache


def zh_family() -> str:
    global _zh_cache
    if _zh_cache is None:
        available = set(tkfont.families())
        for name in ("Microsoft YaHei UI", "Microsoft YaHei", "SimHei"):
            if name in available:
                _zh_cache = name
                break
        else:
            _zh_cache = "TkDefaultFont"
    return _zh_cache


class RubyCanvas(tk.Canvas):
    def __init__(
        self,
        master,
        base_size: int = 34,
        ruby_size: int = 14,
        bg: str = "#ffffff",
        ink: str = "#1f2328",
        ruby_ink: str = "#6b7280",
    ):
        self.base_font = tkfont.Font(family=jp_family(), size=base_size)
        self.ruby_font = tkfont.Font(family=jp_family(), size=ruby_size)
        height = (
            self.ruby_font.metrics("linespace")
            + 4
            + self.base_font.metrics("linespace")
            + 6
        )
        super().__init__(master, bg=bg, highlightthickness=0, bd=0, height=height)
        self._ink = ink
        self._ruby_ink = ruby_ink
        self._segments: tuple[tuple[str, str | None], ...] = ()
        self.bind("<Configure>", lambda _e: self._redraw())

    def show(self, segments) -> None:
        self._segments = tuple(segments)
        total = 0
        for text, reading in self._segments:
            base_w = self.base_font.measure(text)
            ruby_w = self.ruby_font.measure(reading) if reading else 0
            total += max(base_w, ruby_w)
        self.configure(width=max(total + 4, 10))
        self._redraw()

    def clear(self) -> None:
        self._segments = ()
        self.delete("all")

    def _redraw(self) -> None:
        self.delete("all")
        if not self._segments:
            return

        width = self.winfo_width()
        height = self.winfo_height()

        tokens = []
        for text, reading in self._segments:
            base_w = self.base_font.measure(text)
            ruby_w = self.ruby_font.measure(reading) if reading else 0
            tokens.append((text, reading, max(base_w, ruby_w)))

        total = sum(t[2] for t in tokens)
        x = max(0.0, (width - total) / 2)

        ruby_ls = self.ruby_font.metrics("linespace")
        base_ls = self.base_font.metrics("linespace")
        block = ruby_ls + 4 + base_ls
        top = max(0.0, (height - block) / 2)

        for text, reading, token_w in tokens:
            cx = x + token_w / 2
            if reading:
                self.create_text(
                    cx, top, text=reading, font=self.ruby_font, fill=self._ruby_ink, anchor="n"
                )
            self.create_text(
                cx, top + ruby_ls + 4, text=text, font=self.base_font, fill=self._ink, anchor="n"
            )
            x += token_w
