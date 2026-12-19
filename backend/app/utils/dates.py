"""Dates au format 'YYYY-MM-DD', calculées en UTC (comme l'application Next.js)."""

from datetime import UTC, date, datetime, timedelta


def utcnow() -> datetime:
    return datetime.now(UTC)


def today_iso() -> str:
    return utcnow().date().isoformat()


def parse_iso_date(value: str) -> date | None:
    try:
        return date.fromisoformat(value) if len(value) == 10 else None
    except (TypeError, ValueError):
        return None


def week_start(day: date) -> date:
    """Lundi de la semaine ISO contenant `day`."""
    return day - timedelta(days=day.weekday())
