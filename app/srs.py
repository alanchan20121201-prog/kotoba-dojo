"""間隔重複排程（Leitner 盒）。

答對推進一格，答錯退回起點。每格對應的下次複習時間：

    box 0 → 10 分鐘後   （剛答錯，短時間內再撞一次）
    box 1 → 1 天後
    box 2 → 3 天後
    box 3 → 7 天後
    box 4 → 21 天後
    box 5 → 60 天後
"""

from __future__ import annotations

from datetime import datetime, timedelta

INTERVALS = (
    timedelta(minutes=10),
    timedelta(days=1),
    timedelta(days=3),
    timedelta(days=7),
    timedelta(days=21),
    timedelta(days=60),
)

MAX_BOX = len(INTERVALS) - 1

LABELS = ("10 分鐘", "1 天", "3 天", "7 天", "21 天", "60 天")


def schedule(record: dict, correct: bool, now: datetime | None = None) -> dict:
    """更新單詞記錄的 box / due / last，回傳同一個 dict。"""
    now = now or datetime.now()
    box = min(int(record.get("box", 0)) + 1, MAX_BOX) if correct else 0
    record["box"] = box
    record["due"] = (now + INTERVALS[box]).isoformat(timespec="seconds")
    record["last"] = now.isoformat(timespec="seconds")
    return record


def is_due(record: dict, now: datetime | None = None) -> bool:
    raw = record.get("due")
    if not raw:
        return True
    try:
        due = datetime.fromisoformat(raw)
    except (TypeError, ValueError):
        return True
    return due <= (now or datetime.now())


def due_ids(progress: dict, now: datetime | None = None) -> list[str]:
    """回傳所有到期（含從未排程過）的詞 id，逾期最久的排前面。"""
    now = now or datetime.now()
    rows: list[tuple[datetime, str]] = []
    for word_id, record in progress.get("words", {}).items():
        if not isinstance(record, dict) or not is_due(record, now):
            continue
        try:
            due = datetime.fromisoformat(record.get("due") or "")
        except (TypeError, ValueError):
            due = datetime.min
        rows.append((due, word_id))
    rows.sort()
    return [word_id for _due, word_id in rows]


def interval_label(record: dict) -> str:
    box = int(record.get("box", 0))
    box = max(0, min(box, MAX_BOX))
    return LABELS[box]
