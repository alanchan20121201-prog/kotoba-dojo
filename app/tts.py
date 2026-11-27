"""例句朗讀（Windows SAPI）。

沒有依賴套件，透過 PowerShell 呼叫 System.Speech。
開機時在背景偵測有沒有日文語音（Haruka / Ayumi / Ichiro / ja-JP），
沒有就讓 UI 把朗讀按鈕整塊隱藏，不讓使用者點了沒反應。
"""

from __future__ import annotations

import subprocess
import threading

VOICE_KEYWORDS = ("haruka", "ayumi", "ichiro", "ja-jp", "japanese", "日本語")

_PROBE = (
    "Add-Type -AssemblyName System.Speech;"
    "(New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices()"
    "| ForEach-Object { $_.VoiceInfo.Name + '|' + $_.VoiceInfo.Culture.Name }"
)

_cache: dict[str, str | None] = {"voice": None, "ready": False}


def _run(args: list[str], timeout: int = 20) -> str:
    try:
        done = subprocess.run(
            args, capture_output=True, timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return done.stdout.decode("utf-8", "ignore")
    except (OSError, subprocess.SubprocessError):
        return ""


def probe() -> str | None:
    """回傳可用的日文語音名稱，沒有就 None。"""
    output = _run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _PROBE])
    for line in output.splitlines():
        name, _, culture = line.partition("|")
        blob = (name + culture).lower()
        if any(key in blob for key in VOICE_KEYWORDS):
            return name.strip()
    return None


def probe_async(callback) -> None:
    """背景偵測，完成後在主執行緒回呼 callback(voice|None)。"""

    def worker() -> None:
        voice = probe()
        _cache["voice"] = voice
        _cache["ready"] = True
        if callback is not None:
            callback(voice)

    threading.Thread(target=worker, daemon=True).start()


def voice() -> str | None:
    return _cache["voice"]


def ready() -> bool:
    return bool(_cache["ready"])


def speak(text: str, on_done=None) -> None:
    """在背景朗讀，不阻塞 UI。"""
    if not text:
        return
    selected = _cache["voice"]
    select = ""
    if selected:
        safe = selected.replace("'", "''")
        select = f"$s.SelectVoice('{safe}');"
    script = (
        "Add-Type -AssemblyName System.Speech;"
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        + select
        + "$s.Rate=-1;"
        + "[Console]::InputEncoding=[Text.Encoding]::UTF8;"
        + "$t=[Console]::In.ReadToEnd();$s.Speak($t)"
    )

    def worker() -> None:
        try:
            proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            proc.communicate(text.encode("utf-8"), timeout=30)
        except (OSError, subprocess.SubprocessError):
            pass
        finally:
            if on_done is not None:
                on_done()

    threading.Thread(target=worker, daemon=True).start()
