"""共用的介面常數，避免 ui 與各個 mixin 互相 import。"""

from __future__ import annotations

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
    ("cloze_choice", "填充選擇"),
    ("review", "複習"),
    ("wrong", "錯題"),
    ("dictation", "聽寫"),
)

TYPED_MODES = ("typing", "cloze", "dictation")
