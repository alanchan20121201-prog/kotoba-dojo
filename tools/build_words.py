"""把 data/_parts/*.json 合并成 data/words_n5.json，并做完整性校验。

用法：
    python tools/build_words.py
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARTS = ROOT / "data" / "_parts"
OUT = ROOT / "data" / "n5" / "words.json"
RELEASE = ROOT / "release" / "KotobaDojo" / "data" / "n5" / "words.json"

sys.path.insert(0, str(ROOT))
from app.words import parse_display  # noqa: E402

DROP = {"払[はら]ってもらう", "全部[ぜんぶ]の"}


def main() -> None:
    entries: list[dict] = []
    seen_display: set[str] = set()
    seen_written: dict[str, str] = {}
    errors: list[str] = []

    for part in sorted(PARTS.glob("p*.json")):
        for item in json.loads(part.read_text(encoding="utf-8")):
            display = item["display"]
            if display in DROP or display in seen_display:
                continue

            try:
                segments, kana, written = parse_display(display)
            except ValueError as exc:
                errors.append(f"{part.name} {display}: {exc}")
                continue

            if kana != item["kana"]:
                errors.append(f"{part.name} {display}: 读音拼成「{kana}」，应为「{item['kana']}」")
                continue

            if written in seen_written:
                errors.append(f"{part.name} {display}: 与 {seen_written[written]} 书写形重复")
                continue

            seen_display.add(display)
            seen_written[written] = display
            entries.append(item)

    if errors:
        print(f"校验失败 {len(errors)} 条：")
        for e in errors[:40]:
            print("  -", e)
        raise SystemExit(1)

    words = []
    for i, item in enumerate(entries, 1):
        words.append(
            {
                "id": f"w{i:04d}",
                "display": item["display"],
                "kana": item["kana"],
                "meaning": item["meaning"],
                "meaningKeys": item["meaningKeys"],
                "pos": item["pos"],
            }
        )

    payload = {"version": 3, "level": "N5", "lang": "zh-TW", "words": words}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    pos_count: dict[str, int] = {}
    for w in words:
        pos_count[w["pos"]] = pos_count.get(w["pos"], 0) + 1

    # 發布目錄也有一份詞表，這裡一併覆蓋，避免改了來源卻忘了同步
    if (ROOT / "release" / "KotobaDojo").is_dir():
        RELEASE.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / "data" / "levels.json", RELEASE.parent.parent / "levels.json")
        shutil.copy2(OUT, RELEASE)
        print(f"已同步到 {RELEASE.relative_to(ROOT)}")
        ex = ROOT / "data" / "n5" / "examples.json"
        if ex.exists():
            shutil.copy2(ex, RELEASE.parent / "examples.json")
            print("已同步 examples.json")

    print(f"合并完成：{len(words)} 词 → {OUT.relative_to(ROOT)}")
    print("词性分布：", ", ".join(f"{k} {v}" for k, v in sorted(pos_count.items(), key=lambda x: -x[1])))


if __name__ == "__main__":
    main()
