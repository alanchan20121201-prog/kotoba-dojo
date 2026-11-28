"""用本機 VOICEVOX（No.7 アナウンス）批次生成音檔。

流程：合成 wav → 輕微 EQ → 兩段式響度正規化（-16 LUFS）→ 64 kbps MP3。
可重跑：已存在且文字 hash 未變的檔案會跳過。

用法：
    python tools/build_audio.py --level n5
    python tools/build_audio.py --level n5 --only-examples
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.words import load_words  # noqa: E402

ENGINE = "http://127.0.0.1:50021"
SPEAKER = 30  # No.7 / アナウンス
INTONATION = 1.15
SPEED = 1.0
BITRATE = "64k"
SAMPLE_RATE = "24000"
TARGET_LUFS = -16

EQ = (
    "equalizer=f=350:t=q:w=1:g=-2,"
    "equalizer=f=3500:t=q:w=1.2:g=3,"
    "treble=g=2:f=8000"
)

FFMPEG = (
    r"C:\Users\alanc\AppData\Local\Microsoft\WinGet\Packages"
    r"\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"
)


def synth(text: str) -> bytes:
    request = urllib.request.Request(
        ENGINE + f"/audio_query?speaker={SPEAKER}&text={urllib.parse.quote(text)}",
        data=b"",
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        query = json.loads(response.read())
    query["speedScale"] = SPEED
    query["intonationScale"] = INTONATION

    request = urllib.request.Request(
        ENGINE + f"/synthesis?speaker={SPEAKER}",
        data=json.dumps(query).encode(),
        method="POST",
    )
    request.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def measure(path: Path) -> dict:
    result = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(path), "-af",
         f"loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="ignore",
    )
    blob = re.search(r"\{[^{}]+\}", result.stderr, re.S)
    return json.loads(blob.group(0)) if blob else {}


def encode(src: Path, dst: Path) -> None:
    stats = measure(src)
    chain = EQ + ","

    # VOICEVOX 對某些詞會產生靜音，loudnorm 量到 measured_I = -inf；
    # 直接帶進第二段的話 ffmpeg 會報 "Value -inf out of range"。
    measured = None
    if stats:
        try:
            values = tuple(
                float(stats[key])
                for key in ("input_i", "input_tp", "input_lra", "input_thresh")
            )
            if -99 <= values[0] <= 0 and all(math.isfinite(v) for v in values):
                measured = values
        except (KeyError, TypeError, ValueError):
            pass

    if measured:
        chain += (
            f"loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11"
            f":measured_I={measured[0]}:measured_TP={measured[1]}"
            f":measured_LRA={measured[2]}:measured_thresh={measured[3]}"
            ":offset=0:linear=true"
        )
    else:
        chain += f"loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11"
    subprocess.run(
        [FFMPEG, "-y", "-loglevel", "error", "-i", str(src), "-af", chain,
         "-ac", "1", "-ar", SAMPLE_RATE, "-b:a", BITRATE, str(dst)],
        check=True,
    )


def digest(text: str) -> str:
    key = f"{text}|{SPEAKER}|{INTONATION}|{SPEED}"
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--level", default="n5")
    parser.add_argument("--only-examples", action="store_true")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    words = load_words(ROOT / "data" / args.level / "words.json")
    out_dir = ROOT / "data" / args.level / "audio"
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.json"
    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.exists()
        else {}
    )

    jobs: list[tuple[str, str]] = []
    for word in words:
        if not args.only_examples:
            jobs.append((f"{word.id}.mp3", word.written))
        if word.ex_jp:
            jobs.append((f"{word.id}_ex.mp3", word.ex_jp))
    if args.limit:
        jobs = jobs[: args.limit]

    temp = out_dir / "_tmp.wav"
    done = skipped = failed = 0
    started = time.time()
    for index, (name, text) in enumerate(jobs, 1):
        stamp = digest(text)
        target = out_dir / name
        if manifest.get(name) == stamp and target.exists():
            skipped += 1
            continue
        try:
            # 同一個暫存檔重複覆寫，避免每條都刪檔（會觸發安全刪除機制）
            temp.write_bytes(synth(text))
            encode(temp, target)
            manifest[name] = stamp
            done += 1
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print("ERR", name, exc, flush=True)

        if index % 25 == 0:
            elapsed = time.time() - started
            rate = index / elapsed if elapsed else 0
            left = (len(jobs) - index) / rate if rate else 0
            manifest_path.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=0), encoding="utf-8"
            )
            print(
                f"{index}/{len(jobs)} 新產{done} 跳過{skipped} 失敗{failed} 剩約{left/60:.0f}分",
                flush=True,
            )

    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=0), encoding="utf-8")
    temp.unlink(missing_ok=True)
    print(f"完成：新產 {done}，跳過 {skipped}，失敗 {failed}")


if __name__ == "__main__":
    main()
