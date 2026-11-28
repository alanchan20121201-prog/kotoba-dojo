"""進度備份與還原：把各級別的 progress.json 裝進一個 zip。"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

from . import progress


def backup(data_dir: str | Path, dest: str | Path) -> int:
    """把所有 progress.json 寫入 zip，回傳打包的級別數。"""
    root = Path(data_dir)
    target = Path(dest)
    count = 0
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(root.glob("*/progress.json")):
            archive.write(path, arcname=path.relative_to(root).as_posix())
            count += 1
    return count


def inspect(src: str | Path) -> list[str]:
    """只讀取不寫入，回傳 zip 內合法的進度檔路徑。"""
    with zipfile.ZipFile(src) as archive:
        names = []
        for name in archive.namelist():
            parts = Path(name).parts
            if len(parts) != 2 or parts[1] != "progress.json" or name.startswith("/"):
                continue
            if parts[0].startswith(".") or ".." in parts:
                continue
            try:
                data = json.loads(archive.read(name).decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                continue
            if isinstance(data, dict):
                names.append(name)
        return names


def restore(data_dir: str | Path, src: str | Path, names: list[str] | None = None) -> int:
    """還原進度；先完整驗證再寫入，避免還原到一半失败。"""
    root = Path(data_dir)
    with zipfile.ZipFile(src) as archive:
        selected = names if names is not None else inspect(src)
        if not selected:
            raise ValueError("壓縮檔裡沒有可用的進度資料")
        payloads = {}
        for name in selected:
            # 再次驗證，防止呼叫端傳入惡意路徑
            parts = Path(name).parts
            if len(parts) != 2 or parts[1] != "progress.json" or parts[0].startswith(".") or ".." in parts:
                raise ValueError(f"不安全的路徑：{name}")
            payloads[name] = json.loads(archive.read(name).decode("utf-8"))

        for name, data in payloads.items():
            progress.save(root / name, data)
        return len(payloads)
