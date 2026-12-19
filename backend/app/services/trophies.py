"""Progression des trophées Wger à partir des séances de l'utilisateur (port de lib/trophies.ts)."""

import re
from datetime import date, timedelta
from typing import Any

from app.utils.dates import parse_iso_date


def _target_from_description(trophy: dict[str, Any]) -> int:
    match = re.search(r"(\d[\d\s.]*)", trophy.get("description") or "")
    if not match:
        return 1
    return int(re.sub(r"\D", "", match.group(1)) or 0) or 1


def _session_dates(sessions: list[dict[str, Any]]) -> list[date]:
    dates = {parse_iso_date(str(session.get("date") or "")) for session in sessions}
    return sorted(day for day in dates if day is not None)


def _longest_run(days: list[date], step_days: int) -> int:
    longest = current = 0
    previous: date | None = None
    for day in days:
        current = current + 1 if previous and (day - previous).days == step_days else 1
        longest = max(longest, current)
        previous = day
    return longest


def _weekend_streak(days: list[date]) -> int:
    """Plus longue suite de week-ends consécutifs avec une séance le samedi ET le dimanche."""
    weekends: dict[date, set[int]] = {}
    for day in days:
        if day.weekday() in (5, 6):  # samedi, dimanche
            saturday = day - timedelta(days=1) if day.weekday() == 6 else day
            weekends.setdefault(saturday, set()).add(day.weekday())
    complete = sorted(saturday for saturday, seen in weekends.items() if seen == {5, 6})
    return _longest_run(complete, 7)


def _completed_volume(result: dict[str, Any]) -> float:
    sets = result.get("sets") or []
    if sets:
        return sum(
            (s.get("weightUsed") or 0) * (s.get("repsCompleted") or 0)
            for s in sets
            if s.get("completed") and not s.get("skipped")
        )
    reps = result.get("repsCompleted") or result.get("setsCompleted") or 1
    return (result.get("weightUsed") or 0) * reps


def calculate_trophy_progress(trophies: list[dict[str, Any]], sessions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    days = _session_dates(sessions)
    total_volume = sum(
        _completed_volume(result) for session in sessions for result in session.get("exerciseResults") or []
    )
    streak = _longest_run(days, 1)
    weekends = _weekend_streak(days)

    progress = []
    for trophy in sorted((t for t in trophies if not t.get("is_hidden")), key=lambda t: t.get("order", 0)):
        target = _target_from_description(trophy)
        name = (trophy.get("name") or "").lower()
        if trophy.get("trophy_type") == "count":
            current = len(sessions)
        elif trophy.get("trophy_type") == "volume":
            current = round(total_volume)
        elif "week-end" in name or "weekend" in name:
            current = weekends
        else:
            current = streak
        progress.append(
            {
                **trophy,
                "target": target,
                "current": current,
                "progress": min(100, round(current / target * 100)),
                "unlocked": current >= target,
            }
        )
    return progress
