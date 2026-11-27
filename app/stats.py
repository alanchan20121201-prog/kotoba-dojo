"""每日目標與連續天數。"""

from __future__ import annotations

from datetime import date, timedelta

DEFAULT_GOAL = 30
GOAL_CHOICES = (10, 20, 30, 50)
KEEP_DAYS = 400


def today_key(when: date | None = None) -> str:
    return (when or date.today()).isoformat()


def record(progress: dict, when: date | None = None) -> None:
    """記一題，順手裁掉太舊的日期。"""
    daily = progress.setdefault("daily", {})
    key = today_key(when)
    daily[key] = daily.get(key, 0) + 1

    if len(daily) > KEEP_DAYS:
        for old in sorted(daily)[: len(daily) - KEEP_DAYS]:
            daily.pop(old, None)


def today_count(progress: dict, when: date | None = None) -> int:
    return int(progress.get("daily", {}).get(today_key(when), 0))


def streak(progress: dict, when: date | None = None) -> int:
    """連續有答題的天數；今天還沒答就從昨天起算，不會一早顯示 0。"""
    daily = progress.get("daily", {})
    day = when or date.today()
    if not daily.get(day.isoformat()):
        day -= timedelta(days=1)

    count = 0
    while daily.get(day.isoformat()):
        count += 1
        day -= timedelta(days=1)
    return count


def goal(progress: dict) -> int:
    try:
        value = int(progress.get("goal", DEFAULT_GOAL))
    except (TypeError, ValueError):
        return DEFAULT_GOAL
    return value if value > 0 else DEFAULT_GOAL


def cycle_goal(progress: dict) -> int:
    current = goal(progress)
    try:
        index = GOAL_CHOICES.index(current)
    except ValueError:
        index = -1
    return GOAL_CHOICES[(index + 1) % len(GOAL_CHOICES)]
