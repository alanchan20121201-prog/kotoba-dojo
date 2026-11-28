"""JLPT 文法題庫：載入語法點與題目，產生四選一填充題。"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class GrammarQuestion:
    point_id: str
    pattern: str
    meaning: str
    explanation: str
    sentence: str
    options: tuple[str, ...]
    answer_index: int
    note: str = ""

    @property
    def answer_text(self) -> str:
        return self.options[self.answer_index]


@dataclass
class GrammarBank:
    level: str
    points: list[dict] = field(default_factory=list)

    @property
    def total_questions(self) -> int:
        return sum(len(p.get("questions", [])) for p in self.points)

    def all_questions(self) -> list[GrammarQuestion]:
        result: list[GrammarQuestion] = []
        for point in self.points:
            for q in point.get("questions", []):
                options = tuple(q["options"])
                result.append(
                    GrammarQuestion(
                        point_id=point["id"],
                        pattern=point.get("pattern", ""),
                        meaning=point.get("meaning", ""),
                        explanation=point.get("explanation", ""),
                        sentence=q["sentence"],
                        options=options,
                        answer_index=int(q["answer"]),
                        note=q.get("note", ""),
                    )
                )
        return result


def load_bank(path: str | Path) -> GrammarBank:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    points = raw.get("points", [])
    for point in points:
        for q in point.get("questions", []):
            if len(q.get("options", [])) != 4:
                raise ValueError(f"{point['id']} 的題目選項不是 4 個：{q['sentence']}")
            if not (0 <= int(q["answer"]) < 4):
                raise ValueError(f"{point['id']} 的答案索引錯誤：{q['sentence']}")
    return GrammarBank(level=raw.get("level", "n5"), points=points)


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
