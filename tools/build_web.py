"""把詞表嵌進單頁 HTML（手機可用），輸出 web/index.html。

用法：python tools/build_web.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.words import load_levels, load_words  # noqa: E402

TEMPLATE = ROOT / "web" / "app.template.html"
OUTPUT = ROOT / "docs" / "index.html"


def main() -> None:
    levels = load_levels(ROOT / "data")
    payload: dict[str, dict] = {}

    for level in levels:
        words = load_words(ROOT / "data" / level["dir"] / "words.json")
        payload[level["id"]] = {
            "name": level["name"],
            "words": [
                {
                    "id": w.id,
                    "written": w.written,
                    "kana": w.kana,
                    "meaning": w.meaning,
                    "keys": sorted(w.meaning_keys),
                    "pos": w.pos,
                    "ex": w.ex_jp,
                    "exZh": w.ex_zh,
                    "segments": [[text, reading] for text, reading in w.segments],
                }
                for w in words
            ],
        }

    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/{}", data)
    OUTPUT.write_text(html, encoding="utf-8")

    total = sum(len(v["words"]) for v in payload.values())
    print(f"已產生 {OUTPUT.relative_to(ROOT)}：{total} 詞、{len(html) // 1024} KB")


if __name__ == "__main__":
    main()
