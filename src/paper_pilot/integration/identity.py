from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import urlsplit


@dataclass(frozen=True)
class IsoWeek:
    period: str
    start: date
    end: date


def normalize_arxiv_id(value: str) -> str:
    normalized = value.strip()
    if normalized.lower().startswith(("http://", "https://")):
        path = urlsplit(normalized).path.strip("/")
        if path.startswith("abs/"):
            normalized = path[4:]
        elif path.startswith("pdf/"):
            normalized = path[4:]
        else:
            normalized = path
    normalized = re.sub(r"^arxiv:\s*", "", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"\.pdf$", "", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"v\d+$", "", normalized, flags=re.IGNORECASE)
    normalized = normalized.strip()
    if not normalized:
        raise ValueError("arXiv ID 不能为空")
    return normalized


def parse_date(value: str) -> date:
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"无效日期: {value}") from exc
    if parsed.isoformat() != value:
        raise ValueError(f"无效日期: {value}")
    return parsed


def parse_iso_week(value: str) -> IsoWeek:
    match = re.fullmatch(r"(\d{4})-W(\d{2})", value)
    if match is None:
        raise ValueError(f"无效 ISO Week: {value}")
    try:
        start = date.fromisocalendar(int(match.group(1)), int(match.group(2)), 1)
    except ValueError as exc:
        raise ValueError(f"无效 ISO Week: {value}") from exc
    period = iso_week_for_date(start)
    if period.period != value:
        raise ValueError(f"无效 ISO Week: {value}")
    return period


def iso_week_for_date(value: date) -> IsoWeek:
    iso = value.isocalendar()
    start = date.fromisocalendar(iso.year, iso.week, 1)
    return IsoWeek(period=f"{iso.year}-W{iso.week:02d}", start=start, end=start + timedelta(days=6))


def iter_dates(start: date, end: date) -> Iterator[date]:
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)
