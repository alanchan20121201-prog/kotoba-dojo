"""匯入自訂詞表，輸出與 data/<level>/words.json 相同的格式。

支援三種來源：
  * JSON：{ "words": [...], "examples": { "食べる": ["日文例句", "中文翻譯"] } }
  * CSV ：display,kana,meaning,pos（也接受中文表頭）
  * 純文字：每行「食[た]べる<TAB>吃」或「食[た]べる,吃」

display 必須使用 ruby 標記（漢字[假名]），例如 食[た]べる、学校[がっこう]。
"""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from .words import parse_display


def _clean(value) -> str:
    return str(value or "").strip()


def _is_kana(value: str) -> bool:
    """判断是否整串都是假名，用來分辨三欄 CSV 的第二欄。"""
    text = _clean(value)
    return bool(text) and all(
        "\u3040" <= ch <= "\u30ff" for ch in text
    )


def _normalize(item: dict, index: int) -> dict:
    display = _clean(item.get("display") or item.get("日文") or item.get("word"))
    if not display:
        raise ValueError(f"第 {index} 筆缺少日文詞")

    try:
        segments, kana, written = parse_display(display)
    except ValueError as exc:
        raise ValueError(f"第 {index} 筆「{display}」格式錯誤：{exc}") from exc

    given = _clean(item.get("kana") or item.get("假名"))
    if given and given != kana:
        raise ValueError(
            f"第 {index} 筆「{display}」的假名「{given}」與標記不一致（應為「{kana}」）"
        )

    meaning = _clean(item.get("meaning") or item.get("中文"))
    if not meaning:
        raise ValueError(f"第 {index} 筆缺少中文意思")

    pos = _clean(item.get("pos") or item.get("詞性"))
    keys = item.get("meaningKeys") or [meaning]
    if not isinstance(keys, list) or not keys:
        keys = [meaning]

    return {
        "id": _clean(item.get("id")) or f"c{index:04d}",
        "display": display,
        "kana": kana,
        "meaning": meaning,
        "meaningKeys": [str(key) for key in keys],
        "pos": pos,
        "tags": list(item.get("tags") or []),
    }


def parse_text(text: str, suffix: str = "") -> tuple[list[dict], dict]:
    """回傳 (words, examples)。"""
    suffix = suffix.lower()
    words: list[dict] = []

    if suffix == ".json":
        raw = json.loads(text)
        items = raw.get("words", [])
        examples = raw.get("examples", {})
    elif suffix == ".csv":
        rows = [row for row in csv.reader(io.StringIO(text)) if any(c.strip() for c in row)]
        if not rows:
            raise ValueError("詞表是空的")
        header = [cell.strip().lower() for cell in rows[0]]
        header_keys = {"display", "word", "日文", "單字", "kana", "假名",
                       "meaning", "中文", "pos", "詞性"}
        if any(cell in header_keys for cell in header):
            items = [
                {key: row[i] for i, key in enumerate(header) if i < len(row)}
                for row in rows[1:]
            ]
        else:
            # 沒有表頭：依欄數推斷 display[, kana], meaning[, pos]
            items = []
            for row in rows:
                if len(row) >= 4:
                    items.append({"display": row[0], "kana": row[1],
                                  "meaning": row[2], "pos": row[3]})
                elif len(row) == 3:
                    if _is_kana(row[1]):
                        items.append({"display": row[0], "kana": row[1], "meaning": row[2]})
                    else:
                        items.append({"display": row[0], "meaning": row[1], "pos": row[2]})
                else:
                    items.append({"display": row[0], "meaning": row[1]})
        examples = {}
    else:
        items = []
        examples = {}
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "\t" in line:
                display, meaning = line.split("\t", 1)
            elif "," in line:
                display, meaning = line.split(",", 1)
            else:
                raise ValueError(f"無法辨識這一行：{line}")
            items.append({"display": display, "meaning": meaning})

    if not isinstance(items, list) or not items:
        raise ValueError("詞表是空的")
    if not isinstance(examples, dict):
        examples = {}

    normalized = [_normalize(item, i) for i, item in enumerate(items, 1)]
    seen = set()
    for word in normalized:
        if word["id"] in seen:
            raise ValueError(f"id 重複：{word['id']}")
        seen.add(word["id"])

    if len(normalized) < 4:
        raise ValueError("自訂詞表至少需要 4 個詞")
    return normalized, examples


def install(data_dir: str | Path, words: list[dict], examples: dict) -> Path:
    """寫入 data/custom/ 並在 levels.json 註冊，回傳詞表路徑。"""
    root = Path(data_dir)
    target = root / "custom"
    target.mkdir(parents=True, exist_ok=True)
    (target / "words.json").write_text(
        json.dumps({"words": words}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (target / "examples.json").write_text(
        json.dumps(examples, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    manifest_path = root / "levels.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {"version": 1, "default": "n5", "levels": []}
    if not any(level.get("id") == "custom" for level in manifest.get("levels", [])):
        manifest.setdefault("levels", []).append(
            {"id": "custom", "name": "自訂", "dir": "custom", "desc": "自訂詞表"}
        )
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return target / "words.json"
