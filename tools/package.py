"""把詞表、例句、音檔、手機版網頁放進打包資料夾並做成 zip。

用法：python tools/package.py <打包資料夾> [輸出 zip]
例如：python tools/package.py release/KotobaDojo14 release/KotobaDojo-win64.zip
"""

from __future__ import annotations

import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def copy_data(bundle: Path) -> tuple[int, float]:
    src = ROOT / "data"
    dst = bundle / "data"
    dst.mkdir(parents=True, exist_ok=True)

    shutil.copy2(src / "levels.json", dst / "levels.json")
    for level in ("n5", "n4"):
        target = dst / level
        target.mkdir(parents=True, exist_ok=True)
        for name in ("words.json", "examples.json"):
            source = src / level / name
            if source.exists():
                shutil.copy2(source, target / name)

    # 文法題庫（別漏，否則 EXE 內文法題會顯示「沒有題目」）
    grammar_src = src / "grammar"
    if grammar_src.exists():
        grammar_dst = dst / "grammar"
        grammar_dst.mkdir(parents=True, exist_ok=True)
        for path in sorted(grammar_src.glob("*.json")):
            shutil.copy2(path, grammar_dst / path.name)

    # 音檔：只放 mp3 與 manifest，不放暫存檔與使用者資料
    audio_src = src / "n5" / "audio"
    audio_dst = dst / "n5" / "audio"
    if audio_src.exists():
        audio_dst.mkdir(parents=True, exist_ok=True)
        count = 0
        size = 0.0
        for path in sorted(audio_src.glob("*.mp3")):
            shutil.copy2(path, audio_dst / path.name)
            count += 1
            size += path.stat().st_size
        manifest = audio_src / "manifest.json"
        if manifest.exists():
            shutil.copy2(manifest, audio_dst / manifest.name)
        return count, size / 1024 / 1024
    return 0, 0.0


def make_zip(bundle: Path, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(bundle.rglob("*")):
            if path.is_file():
                archive.write(path, arcname=(bundle.name / path.relative_to(bundle)).as_posix())


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    bundle = Path(sys.argv[1]).resolve()
    if not bundle.is_dir():
        raise SystemExit(f"找不到打包資料夾：{bundle}")
    output = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else ROOT / "release" / "KotobaDojo-win64.zip"

    count, size = copy_data(bundle)

    # 手機版網頁
    web_dst = bundle / "web"
    web_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "docs" / "index.html", web_dst / "index.html")

    make_zip(bundle, output)
    print(f"音檔 {count} 個（{size:.1f} MB）")
    print(f"zip：{output}（{output.stat().st_size / 1024 / 1024:.1f} MB）")


if __name__ == "__main__":
    main()
