"""实时出题：每次点下一题才生成，选项顺序每次都不同。"""

from __future__ import annotations

import random
from collections import Counter, deque
from dataclasses import dataclass

from .words import Word

DIRECTIONS = ("jp2zh", "zh2jp")


@dataclass(frozen=True)
class Question:
    direction: str
    word: Word
    options: tuple[str, ...]
    answer_index: int
    prompt: str = ""  # 填充題的挖空例句

    @property
    def answer_text(self) -> str:
        return self.options[self.answer_index]


class QuestionFactory:
    """保证：恰好 4 个互不相同的选项、有且仅有一个正确答案、最近不重复。"""

    def __init__(self, words: list[Word], recent_window: int = 15, rng: random.Random | None = None):
        if len(words) < 4:
            raise ValueError("词表至少需要 4 个词")
        self.words = list(words)
        self.rng = rng or random.Random()
        self.recent: deque[str] = deque(maxlen=recent_window)

        # 「中 → 日」時，若某個中文義項對應多個日文詞，題目本身就沒有唯一答案，
        # 因此這類詞只出現在「日 → 中」方向。
        key_count = Counter()
        for word in self.words:
            key_count.update(word.meaning_keys)
        self.shared_keys = {k for k, c in key_count.items() if c > 1}

    def next(self, direction: str | None = None, only_ids: set[str] | None = None) -> Question:
        if direction == "cloze_choice":
            for _ in range(40):
                q = self.cloze_choice(only_ids)
                if q is not None:
                    return q
            raise RuntimeError("無法產生填充選擇題")
        for _ in range(40):
            q = self._try(direction or self.rng.choice(DIRECTIONS), only_ids)
            if q is not None:
                self.recent.append(q.word.id)
                return q
        raise RuntimeError("无法生成合法题目：词表中同义词或同形词过多，请检查 meaningKeys")

    def cloze_choice(self, only_ids: set[str] | None = None) -> Question | None:
        """JLPT 填充選擇題：例句挖空，四選一選出填入的詞。"""
        source = self.words if only_ids is None else [w for w in self.words if w.id in only_ids]
        candidates = [w for w in source if w.id not in self.recent] or source
        self.rng.shuffle(candidates)

        for target in candidates:
            sentence = target.ex_jp
            if not sentence:
                continue
            # 找出例句裡的目標詞（書寫形或假名）
            filled = None
            for token in (target.written, target.kana):
                if token and token in sentence:
                    filled = token
                    break
            if filled is None:
                continue

            pool = [
                w for w in self.words
                if w.id != target.id
                and not (w.meaning_keys & target.meaning_keys)
                and w.written != target.written
            ]
            # 同詞性優先、長度接近
            same_pos = [w for w in pool if w.pos == target.pos]
            near = [w for w in same_pos if abs(len(w.written) - len(filled)) <= 2]
            if len(near) >= 3:
                picks = self.rng.sample(near, 3)
            elif len(same_pos) >= 3:
                picks = self.rng.sample(same_pos, 3)
            elif len(pool) >= 3:
                picks = self.rng.sample(pool, 3)
            else:
                continue

            options = [filled] + [w.written for w in picks]
            if len(set(options)) != 4:
                continue
            self.rng.shuffle(options)
            prompt = sentence.replace(filled, "＿＿", 1)
            self.recent.append(target.id)
            return Question("cloze_choice", target, tuple(options),
                            options.index(filled), prompt)
        return None

    def pick_word(self, only_ids: set[str] | None = None):
        """給打字 / 挖空模式抽一個目標詞（不含選項）。"""
        source = self.words if only_ids is None else [w for w in self.words if w.id in only_ids]
        if not source:
            source = self.words
        candidates = [w for w in source if w.id not in self.recent] or source
        word = self.rng.choice(candidates)
        self.recent.append(word.id)
        return word

    def _try(self, direction: str, only_ids: set[str] | None = None) -> Question | None:
        source = self.words if only_ids is None else [w for w in self.words if w.id in only_ids]
        if direction == "zh2jp":
            unambiguous = [w for w in source if not (w.meaning_keys & self.shared_keys)]
            if unambiguous:
                source = unambiguous
        if not source:
            return None
        candidates = [w for w in source if w.id not in self.recent] or source
        target = self.rng.choice(candidates)

        # 同义词绝不能当干扰项，否则会出现两个正确答案；
        # 共享例句的詞也排掉，避免「看例句就知道答案」的錯覺。
        pool = [
            w
            for w in self.words
            if w.id != target.id
            and not (w.meaning_keys & target.meaning_keys)
            and not (w.ex_jp and w.ex_jp == target.ex_jp)
        ]
        if direction == "zh2jp":
            pool = [w for w in pool if w.written != target.written]
        if len(pool) < 3:
            return None

        # 干擾項品質：同詞性優先，其次長度接近，
        # 才不會出現一看就不可能的選項。
        same_pos = [w for w in pool if w.pos == target.pos]
        near = [w for w in same_pos if abs(len(w.kana) - len(target.kana)) <= 2]
        if len(near) >= 3:
            picks = self.rng.sample(near, 3)
        elif len(same_pos) >= 3:
            picks = self.rng.sample(same_pos, 3)
        else:
            near_pool = [w for w in pool if abs(len(w.kana) - len(target.kana)) <= 2]
            picks = self.rng.sample(near_pool if len(near_pool) >= 3 else pool, 3)

        text = (lambda w: w.meaning) if direction == "jp2zh" else (lambda w: w.written)
        options = [text(target)] + [text(w) for w in picks]
        if len(set(options)) != 4:
            return None

        self.rng.shuffle(options)
        return Question(direction, target, tuple(options), options.index(text(target)))
