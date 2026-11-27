"""打字作答：假名正規化與例句挖空。"""

from __future__ import annotations

KATAKANA_TO_HIRAGANA = {chr(0x30A1 + i): chr(0x3041 + i) for i in range(0x60)}


def normalize(text: str) -> str:
    """去掉空白、把片假名轉平假名、去掉句尾標點。"""
    value = (text or "").strip().replace(" ", "").replace("\u3000", "")
    folded = "".join(KATAKANA_TO_HIRAGANA.get(ch, ch) for ch in value)
    return folded.rstrip("。、，,.")


def accepts(answer: str, word) -> bool:
    """假名或漢字書寫形都算對。"""
    value = normalize(answer)
    if not value:
        return False
    return value in {normalize(word.kana), normalize(word.written)}


def cloze_prompt(word) -> str | None:
    """把例句裡的目標詞挖掉；挖不到就回傳 None。"""
    sentence = word.ex_jp or ""
    if not sentence:
        return None
    for target in (word.written, word.kana):
        if target and target in sentence:
            return sentence.replace(target, "＿＿", 1)
    return None
