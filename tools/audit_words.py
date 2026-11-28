"""詞表審核：自動檢查可疑條目。

用法：
    python tools/audit_words.py                    # 檢查 N5
    python tools/audit_words.py --level n4         # 檢查 N4
    python tools/audit_words.py --full             # 同時列出完整詞表
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.words import KANJI_RE, parse_display  # noqa: E402

KANA_RE = re.compile(r"^[\u3041-\u309f\u30a1-\u30fa\u30fc・ー]+$")
MEANING_OK = re.compile(r"^[\u4e00-\u9fff\u3005（）()「」、，。·．\-～\sA-Za-z0-9]+$")

# 常見簡體字（出現在釋義就要改）
SIMPLIFIED = set(
    "学门车马语读说见贝东长书发头关开听买卖费银钱饭馆习练题问谢让认讲词汉时岁样这么点热爱乐欢图画电视脑网号码机艺术专业务单双个们从众来后里对难应该经验济给带张纸笔读写鸟鱼龙龟齿页风飞云军农运远边过还进这会万与为于无旧阳阴队阶际陆险随韩顺须项顾预领颜类饮驾骑鸡鸭麦黄齐儿几优传伤价伟体余债倾偿储兑"
)

POS_OK = {"名詞", "動詞", "い形容詞", "な形容詞", "副詞", "接續詞", "代名詞", "疑問詞", "連體詞", "數量詞"}


def main() -> None:
    level = "n5"
    if "--level" in sys.argv:
        index = sys.argv.index("--level")
        if index + 1 < len(sys.argv):
            level = sys.argv[index + 1]
    data = json.loads((ROOT / "data" / level / "words.json").read_text(encoding="utf-8"))
    words = data["words"]

    problems: list[str] = []

    kana_map: dict[str, list[str]] = defaultdict(list)
    meaning_map: dict[str, list[str]] = defaultdict(list)
    for w in words:
        kana_map[w["kana"]].append(w["display"])
        meaning_map[w["meaning"]].append(w["display"])

        segments, kana, written = parse_display(w["display"])
        if kana != w["kana"]:
            problems.append(f"讀音不符 {w['id']} {w['display']} → {kana} ≠ {w['kana']}")

        for text, reading in segments:
            if reading is None:
                continue
            if not KANA_RE.match(reading):
                problems.append(f"假名異常 {w['id']} {w['display']} 讀音「{reading}」")
            if len(KANJI_RE.findall(text)) > 1:
                problems.append(f"一段多漢字 {w['id']} {w['display']} 段「{text}」")

        bad = SIMPLIFIED & set(w["meaning"])
        if bad:
            problems.append(f"簡體字 {w['id']} {w['display']} 釋義「{w['meaning']}」→ {''.join(sorted(bad))}")

        if not MEANING_OK.match(w["meaning"]):
            problems.append(f"釋義含可疑字元 {w['id']} {w['display']} 「{w['meaning']}」")

        if w["pos"] not in POS_OK:
            problems.append(f"詞性異常 {w['id']} {w['pos']}")

        if len(w["meaning"]) > 9:
            problems.append(f"釋義過長 {w['id']} {w['display']} 「{w['meaning']}」")

        if not w["meaningKeys"]:
            problems.append(f"缺 meaningKeys {w['id']} {w['display']}")

    for kana, displays in kana_map.items():
        if len(displays) > 1:
            problems.append(f"同音詞 {kana} → {displays}")

    for meaning, displays in meaning_map.items():
        if len(displays) > 2:
            problems.append(f"釋義重複三次以上「{meaning}」→ {displays}")

    print(f"共 {len(words)} 條，發現 {len(problems)} 個待確認項：")
    for p in problems:
        print("  -", p)

    if "--full" in sys.argv:
        print("\n完整詞表：")
        for w in words:
            print(
                f"{w['id']} | {w['display']:<18} | {w['kana']:<14} "
                f"| {w['meaning']:<10} | {w['pos']}"
            )


if __name__ == "__main__":
    main()
