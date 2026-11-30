"""When can a service be booked? Pure functions: no database, no clock.

Opening hours are wall-clock times in the business's time zone (a salon
opens at 10:00 whether or not the clocks changed last night). Slots are
returned as instants in UTC, and a slot's length is real time: a 60-minute
cut lasts 60 minutes even across a daylight-saving change.

All arithmetic happens in UTC. Adding a timedelta to a datetime that carries
a zoneinfo time zone adds wall-clock time, not elapsed time, and comparing
two such datetimes ignores the clock change; both are wrong on the two
nights a year the clocks move.
"""

import uuid
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from itertools import pairwise
from zoneinfo import ZoneInfo

SLOT_STEP = timedelta(minutes=15)
MIN_NOTICE = timedelta(hours=1)
MAX_DAYS = 14


@dataclass(frozen=True)
class OpeningInterval:
    weekday: int  # ISO: 1 = Monday … 7 = Sunday
    opens: time
    closes: time


@dataclass(frozen=True)
class Busy:
    """A resource is taken from start (included) to end (excluded)."""

    resource_id: uuid.UUID
    start: datetime
    end: datetime


@dataclass(frozen=True)
class Slot:
    start: datetime
    end: datetime
    resource_ids: tuple[uuid.UUID, ...]


class InvalidOpeningHours(ValueError):
    pass


def check_week(intervals: Iterable[OpeningInterval]) -> list[OpeningInterval]:
    """Sorted intervals, or InvalidOpeningHours if any is empty or two overlap.

    Back-to-back intervals (10:00-14:00 and 14:00-18:00) are allowed.
    """
    ordered = sorted(intervals, key=lambda i: (i.weekday, i.opens))
    for interval in ordered:
        if not 1 <= interval.weekday <= 7:
            raise InvalidOpeningHours(f"weekday {interval.weekday} is not between 1 and 7")
        if interval.closes <= interval.opens:
            raise InvalidOpeningHours(
                f"day {interval.weekday}: {interval.opens:%H:%M}"
                f" must be before {interval.closes:%H:%M}"
            )
    for previous, current in pairwise(ordered):
        if previous.weekday == current.weekday and current.opens < previous.closes:
            raise InvalidOpeningHours(
                f"day {current.weekday}: {previous.opens:%H:%M}-{previous.closes:%H:%M}"
                f" overlaps {current.opens:%H:%M}-{current.closes:%H:%M}"
            )
    return ordered


def _instant(day: date, wall: time, tz: ZoneInfo) -> datetime | None:
    """The instant (in UTC) a wall-clock time happens, or None if it does not exist that day.

    When clocks go forward (e.g. 02:00 -> 03:00 in Madrid), times in the gap
    never happen. When they go back, the first occurrence is used.
    """
    local = datetime.combine(day, wall, tzinfo=tz)
    instant = local.astimezone(UTC)
    if instant.astimezone(tz).replace(tzinfo=None) != local.replace(tzinfo=None):
        return None
    return instant


def free_slots(
    *,
    opening_hours: Sequence[OpeningInterval],
    resource_ids: Sequence[uuid.UUID],
    duration: timedelta,
    first_day: date,
    days: int,
    tz: ZoneInfo,
    now: datetime,
    busy: Iterable[Busy] = (),
    step: timedelta = SLOT_STEP,
    min_notice: timedelta = MIN_NOTICE,
) -> list[Slot]:
    """Start times, every `step` from each opening, when at least one resource is free.

    A slot must end by closing time, must not start sooner than `min_notice`
    from `now`, and lists every resource free for its whole length.
    """
    if not 1 <= days <= MAX_DAYS:
        raise ValueError(f"days must be between 1 and {MAX_DAYS}")
    if duration <= timedelta(0) or step <= timedelta(0):
        raise ValueError("duration and step must be positive")
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")

    by_weekday: dict[int, list[OpeningInterval]] = defaultdict(list)
    for interval in check_week(opening_hours):
        by_weekday[interval.weekday].append(interval)

    busy_by_resource: dict[uuid.UUID, list[tuple[datetime, datetime]]] = defaultdict(list)
    for b in busy:
        busy_by_resource[b.resource_id].append((b.start.astimezone(UTC), b.end.astimezone(UTC)))

    earliest = now.astimezone(UTC) + min_notice
    slots: list[Slot] = []
    for offset in range(days):
        day = first_day + timedelta(days=offset)
        for interval in by_weekday.get(day.isoweekday(), []):
            closes = _instant(day, interval.closes, tz)
            if closes is None:
                continue
            wall = datetime.combine(day, interval.opens)
            last_wall = datetime.combine(day, interval.closes)
            while wall < last_wall:
                start = _instant(day, wall.time(), tz)
                wall += step
                if start is None or start < earliest:
                    continue
                end = start + duration
                if end > closes:
                    break
                free = tuple(
                    resource_id
                    for resource_id in resource_ids
                    if not any(
                        busy_start < end and start < busy_end
                        for busy_start, busy_end in busy_by_resource[resource_id]
                    )
                )
                if free:
                    slots.append(Slot(start=start, end=end, resource_ids=free))
    return slots
