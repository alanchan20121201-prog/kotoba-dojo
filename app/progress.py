"""答题进度持久化，原子写入，路径不可写时静默跳过。"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

DEFAULT = {"answered": 0, "correct": 0, "words": {}, "wrong": [], "daily": {}, "goal": 30}


def load(path: str | Path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"answered": 0, "correct": 0, "words": {}, "wrong": [], "daily": {}, "goal": 30}
    base = {"answered": 0, "correct": 0, "words": {}, "wrong": [], "daily": {}, "goal": 30}
    base.update({k: data[k] for k in base if k in data})
    if not isinstance(base["words"], dict):
        base["words"] = {}
    for record in base["words"].values():
        if isinstance(record, dict):
            record.setdefault("seen", 0)
            record.setdefault("correct", 0)
            record.setdefault("box", 0)  # 沒有 due 的舊資料會在下次複習時立刻到期
    if not isinstance(base["wrong"], list):
        base["wrong"] = []
    if not isinstance(base["daily"], dict):
        base["daily"] = {}
    return base


def save(path: str | Path, data: dict) -> None:
    target = Path(path)
    tmp_path = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(dir=str(target.parent), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
        os.replace(tmp_path, target)
    except OSError:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
