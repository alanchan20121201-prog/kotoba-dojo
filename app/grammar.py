"""JLPT 文法題庫：填空（文の文法1）、句子排序（文の文法2）、文章填空。

三種題型共用四選一介面，以 kind 區分顯示方式：
    blank   — 單句挖空
    order   — 四個詞組排成句子，問 ★ 位置
    passage — 短文中挖空，考上下文
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class GrammarQuestion:
    kind: str  # blank / order / passage
    point_id: str
    pattern: str
    meaning: str
    explanation: str
    sentence: str
    options: tuple[str, ...]
    answer_index: int
    note: str = ""
    prompt_zh: str = ""

    @property
    def answer_text(self) -> str:
        return self.options[self.answer_index]


@dataclass
class GrammarBank:
    level: str
    points: list[dict] = field(default_factory=list)
    order_items: list[dict] = field(default_factory=list)
    passages: list[dict] = field(default_factory=list)

    @property
    def total_questions(self) -> int:
        blanks = sum(len(p.get("questions", [])) for p in self.points)
        orders = len(self.order_items)
        reads = sum(len(p.get("blanks", [])) for p in self.passages)
        return blanks + orders + reads

    def all_questions(self) -> list[GrammarQuestion]:
        result: list[GrammarQuestion] = []

        for point in self.points:
            for q in point.get("questions", []):
                result.append(
                    GrammarQuestion(
                        kind="blank",
                        point_id=point["id"],
                        pattern=point.get("pattern", ""),
                        meaning=point.get("meaning", ""),
                        explanation=point.get("explanation", ""),
                        sentence=q["sentence"],
                        options=tuple(q["options"]),
                        answer_index=int(q["answer"]),
                        note=q.get("note", ""),
                    )
                )

        for i, item in enumerate(self.order_items):
            parts = list(item["parts"])
            if len(parts) != 4:
                continue
            star = parts[2]  # ★ 固定在第三格（JLPT 慣例）
            options = parts[:]
            random.Random(i).shuffle(options)
            result.append(
                GrammarQuestion(
                    kind="order",
                    point_id=f"order-{i}",
                    pattern="句子排序",
                    meaning=item.get("zh", ""),
                    explanation=item.get("note", ""),
                    sentence="＿＿　＿＿　★　＿＿",
                    options=tuple(options),
                    answer_index=options.index(star),
                    note=item.get("note", ""),
                    prompt_zh=item.get("zh", ""),
                )
            )

        for p_index, passage in enumerate(self.passages):
            text = passage["text"]
            for blank in passage.get("blanks", []):
                bid = blank["id"]
                # 文章顯示：目前題目的空標 ★，其餘標數字
                rendered = text
                for other in passage.get("blanks", []):
                    mark = "★" if other["id"] == bid else f"（{other['id']}）"
                    rendered = rendered.replace("{{" + str(other["id"]) + "}}", mark)
                result.append(
                    GrammarQuestion(
                        kind="passage",
                        point_id=f"passage-{p_index}-{bid}",
                        pattern="文章填空",
                        meaning=passage.get("zh", ""),
                        explanation=blank.get("note", ""),
                        sentence=rendered,
                        options=tuple(blank["options"]),
                        answer_index=int(blank["answer"]),
                        note=blank.get("note", ""),
                        prompt_zh=passage.get("zh", ""),
                    )
                )

        return result


def load_bank(path: str | Path) -> GrammarBank:
    path = Path(path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    points = raw.get("points", [])

    for point in points:
        for q in point.get("questions", []):
            if len(q.get("options", [])) != 4:
                raise ValueError(f"{point['id']} 選項不是 4 個：{q['sentence']}")
            if not (0 <= int(q["answer"]) < 4):
                raise ValueError(f"{point['id']} 答案索引錯誤：{q['sentence']}")

    base = path.with_name(path.stem + "_order.json")
    order_items: list[dict] = []
    if base.exists():
        order_raw = json.loads(base.read_text(encoding="utf-8"))
        order_items = order_raw.get("questions", [])
        for item in order_items:
            if len(item.get("parts", [])) != 4:
                raise ValueError(f"排序題片段不是 4 個：{item.get('parts')}")

    read_path = path.with_name(path.stem + "_reading.json")
    passages: list[dict] = []
    if read_path.exists():
        read_raw = json.loads(read_path.read_text(encoding="utf-8"))
        passages = read_raw.get("passages", [])
        for passage in passages:
            for blank in passage.get("blanks", []):
                if len(blank.get("options", [])) != 4:
                    raise ValueError(f"文章填空選項不是 4 個：{blank}")
                if not (0 <= int(blank["answer"]) < 4):
                    raise ValueError(f"文章填空答案錯誤：{blank}")

    return GrammarBank(
        level=raw.get("level", "n5"),
        points=points,
        order_items=order_items,
        passages=passages,
    )


class GrammarQuiz:
    """從題庫抽題，短期內不重複。"""

    def __init__(self, bank: GrammarBank, rng: random.Random | None = None):
        self.bank = bank
        self.rng = rng or random.Random()
        self.questions = bank.all_questions()
        self.order: list[int] = []
        self.cursor = 0

    def next(self) -> GrammarQuestion | None:
        if not self.questions:
            return None
        if self.cursor >= len(self.order):
            self.order = list(range(len(self.questions)))
            self.rng.shuffle(self.order)
            self.cursor = 0
        question = self.questions[self.order[self.cursor]]
        self.cursor += 1
        return question

    def shuffle_options(self, question: GrammarQuestion) -> tuple[tuple[str, ...], int]:
        options = list(question.options)
        self.rng.shuffle(options)
        return tuple(options), options.index(question.answer_text)
