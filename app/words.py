"""词表加载与 ruby 标记解析。

display 语法：
    "学[がく]生[せい]"      每段汉字后接方括号读音
    "学校[がっこう]"        连浊/促音便的词整词一个读音
    "朝[あさ]ご飯[はん]"    段内可含假名，方括号只覆盖汉字部分
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

KANJI_RE = re.compile(r"[\u4e00-\u9fff\u3005]+")
TOKEN_RE = re.compile(r"([^\[\]]+)\[([^\[\]]*)\]|([^\[\]]+)")


@dataclass(frozen=True)
class Word:
    id: str
    display: str
    kana: str
    meaning: str
    meaning_keys: frozenset[str]
    pos: str
    tags: tuple[str, ...]
    segments: tuple[tuple[str, str | None], ...]
    written: str
    ex_jp: str = ""
    ex_zh: str = ""


def parse_display(display: str) -> tuple[tuple[tuple[str, str | None], ...], str, str]:
    """返回 (segments, 拼出的假名, 不含括号的书写形)。"""
    segments: list[tuple[str, str | None]] = []
    kana: list[str] = []
    written: list[str] = []

    for match in TOKEN_RE.finditer(display):
        base, reading, plain = match.groups()

        if plain is not None:
            segments.append((plain, None))
            kana.append(plain)
            written.append(plain)
            continue

        cursor = 0
        hit = False
        for kanji in KANJI_RE.finditer(base):
            hit = True
            if kanji.start() > cursor:
                pre = base[cursor : kanji.start()]
                segments.append((pre, None))
                kana.append(pre)
                written.append(pre)
            segments.append((kanji.group(), reading))
            kana.append(reading)
            written.append(kanji.group())
            cursor = kanji.end()
        if not hit:
            raise ValueError(f"「{base}[{reading}]」里没有汉字，方括号无处可挂")
        if cursor < len(base):
            tail = base[cursor:]
            segments.append((tail, None))
            kana.append(tail)
            written.append(tail)

    return tuple(segments), "".join(kana), "".join(written)


def load_words(path: str | Path) -> list[Word]:
    path = Path(path)
    raw = json.loads(path.read_text(encoding="utf-8"))

    # 同層若有 examples.json，就按書寫形（如「食べる」）合併例句
    examples: dict[str, list[str]] = {}
    ex_path = path.parent / "examples.json"
    if ex_path.exists():
        try:
            examples = json.loads(ex_path.read_text(encoding="utf-8"))
        except ValueError:
            examples = {}

    words: list[Word] = []
    seen: set[str] = set()

    for item in raw.get("words", []):
        wid = item["id"]
        if wid in seen:
            raise ValueError(f"id 重复：{wid}")
        seen.add(wid)

        segments, kana, written = parse_display(item["display"])
        if kana != item["kana"]:
            raise ValueError(
                f"{wid}「{item['display']}」拼出的读音是「{kana}」，"
                f"与 kana「{item['kana']}」不一致"
            )

        words.append(
            Word(
                id=wid,
                display=item["display"],
                kana=item["kana"],
                meaning=item["meaning"],
                meaning_keys=frozenset(item.get("meaningKeys") or [item["meaning"]]),
                pos=item.get("pos", ""),
                tags=tuple(item.get("tags") or []),
                segments=segments,
                written=written,
                ex_jp=(examples.get(written) or ["", ""])[0],
                ex_zh=(examples.get(written) or ["", ""])[1],
            )
        )

    if len(words) < 4:
        raise ValueError(f"词表至少需要 4 个词，当前只有 {len(words)} 个")
    return words


def load_levels(data_dir: str | Path) -> list[dict]:
    """讀 levels.json，只回傳實際有詞表的級別。"""
    data_dir = Path(data_dir)
    try:
        manifest = json.loads((data_dir / "levels.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [{"id": "n5", "name": "N5", "dir": "n5", "desc": ""}]

    levels = []
    for level in manifest.get("levels", []):
        if (data_dir / level.get("dir", level["id"]) / "words.json").exists():
            levels.append(level)
    return levels or [{"id": "n5", "name": "N5", "dir": "n5", "desc": ""}]
