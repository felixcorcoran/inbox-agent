"""Availability with the database around it: the week, the bookings, the slots.

The pure calculation is in domain/availability.py; this loads what it needs.
Used by the availability endpoint, the agent's tools and draft approval.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import Connection, text

from inbox_api.domain.availability import Busy, OpeningInterval, Slot, free_slots


@dataclass(frozen=True)
class Service:
    id: uuid.UUID
    name: str
    duration_minutes: int
    price_cents: int | None


def tenant_timezone(db: Connection, tenant_id: uuid.UUID) -> ZoneInfo:
    name = db.execute(
        text("select timezone from tenants where id = :t"), {"t": tenant_id}
    ).scalar_one()
    return ZoneInfo(name)


def active_service(db: Connection, tenant_id: uuid.UUID, service_id: uuid.UUID) -> Service | None:
    row = db.execute(
        text(
            "select id, name, duration_minutes, price_cents from services"
            " where tenant_id = :t and id = :id and active"
        ),
        {"t": tenant_id, "id": service_id},
    ).one_or_none()
    return Service(**row._asdict()) if row else None


def active_resources(db: Connection, tenant_id: uuid.UUID) -> dict[uuid.UUID, str]:
    rows = db.execute(
        text("select id, name from resources where tenant_id = :t and active order by name, id"),
        {"t": tenant_id},
    ).all()
    return {r.id: r.name for r in rows}


def week(db: Connection, tenant_id: uuid.UUID) -> list[OpeningInterval]:
    rows = db.execute(
        text(
            "select weekday, opens, closes from opening_hours"
            " where tenant_id = :t order by weekday, opens"
        ),
        {"t": tenant_id},
    ).all()
    return [OpeningInterval(r.weekday, r.opens, r.closes) for r in rows]


def busy(db: Connection, tenant_id: uuid.UUID, start: datetime, end: datetime) -> list[Busy]:
    rows = db.execute(
        text(
            "select resource_id, lower(during) as start, upper(during) as end from bookings"
            " where tenant_id = :t and status = 'confirmed'"
            " and during && tstzrange(:start, :end, '[)')"
        ),
        {"t": tenant_id, "start": start, "end": end},
    ).all()
    return [Busy(r.resource_id, r.start, r.end) for r in rows]


def slots(
    db: Connection,
    tenant_id: uuid.UUID,
    service: Service,
    first_day: date,
    days: int,
    *,
    now: datetime | None = None,
) -> tuple[ZoneInfo, list[Slot]]:
    tz = tenant_timezone(db, tenant_id)
    window_start = datetime.combine(first_day, datetime.min.time(), tzinfo=tz)
    window_end = window_start + timedelta(days=days + 1)
    return tz, free_slots(
        opening_hours=week(db, tenant_id),
        resource_ids=list(active_resources(db, tenant_id)),
        duration=timedelta(minutes=service.duration_minutes),
        first_day=first_day,
        days=days,
        tz=tz,
        now=now or datetime.now(UTC),
        busy=busy(db, tenant_id, window_start, window_end),
    )


def free_resource_at(
    db: Connection,
    tenant_id: uuid.UUID,
    service: Service,
    start: datetime,
    resource_id: uuid.UUID | None = None,
    *,
    now: datetime | None = None,
) -> uuid.UUID | None:
    """A resource free for the whole service from `start`, or None if the slot is not bookable.

    Uses the same rules as the slots offered (opening hours, notice, bookings),
    so nothing can be proposed or approved that availability would not offer.
    """
    tz = tenant_timezone(db, tenant_id)
    day = start.astimezone(tz).date()
    _, day_slots = slots(db, tenant_id, service, day, 1, now=now)
    for slot in day_slots:
        if slot.start == start:
            if resource_id is None:
                return slot.resource_ids[0]
            return resource_id if resource_id in slot.resource_ids else None
    return None
