"""What a business offers, who provides it, when it is open, and when it is free."""

import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query, status
from psycopg import errors as pg
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError

from inbox_api.domain.availability import (
    MAX_DAYS,
    InvalidOpeningHours,
    OpeningInterval,
    check_week,
    free_slots,
)
from inbox_api.http.deps import CurrentMember, UserDb
from inbox_api.http.errors import ApiError

router = APIRouter(prefix="/tenants/{tenant_id}")

ShortName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Minutes = Annotated[int, Field(ge=5, le=480, multiple_of=5)]
Cents = Annotated[int, Field(ge=0, le=10_000_000)]


# ---------------------------------------------------------------- services


class ServiceOut(BaseModel):
    id: uuid.UUID
    name: str
    duration_minutes: int
    price_cents: int | None = Field(description="null: the price is given on request")
    active: bool


class ServiceCreate(BaseModel):
    name: ShortName
    duration_minutes: Minutes
    price_cents: Cents | None = None


class ServiceUpdate(BaseModel):
    name: ShortName | None = None
    duration_minutes: Minutes | None = None
    price_cents: Cents | None = None
    clear_price: bool = Field(default=False, description="Set the price to 'on request'")
    active: bool | None = None


def duplicate_name(exc: IntegrityError) -> ApiError:
    if isinstance(exc.orig, pg.UniqueViolation):
        return ApiError(409, "name-taken", "Another one already has this name")
    raise exc


@router.get("/services")
def list_services(member: CurrentMember, db: UserDb) -> list[ServiceOut]:
    rows = db.execute(
        text(
            "select id, name, duration_minutes, price_cents, active from services"
            " where tenant_id = :t order by active desc, name"
        ),
        {"t": member.tenant_id},
    ).all()
    return [ServiceOut.model_validate(r._asdict()) for r in rows]


@router.post("/services", status_code=status.HTTP_201_CREATED)
def create_service(body: ServiceCreate, member: CurrentMember, db: UserDb) -> ServiceOut:
    member.require_owner()
    try:
        with db.begin_nested():
            row = db.execute(
                text(
                    "insert into services (tenant_id, name, duration_minutes, price_cents)"
                    " values (:t, :name, :minutes, :price)"
                    " returning id, name, duration_minutes, price_cents, active"
                ),
                {
                    "t": member.tenant_id,
                    "name": body.name,
                    "minutes": body.duration_minutes,
                    "price": body.price_cents,
                },
            ).one()
    except IntegrityError as exc:
        raise duplicate_name(exc) from exc
    return ServiceOut.model_validate(row._asdict())


@router.patch("/services/{service_id}")
def update_service(
    service_id: uuid.UUID, body: ServiceUpdate, member: CurrentMember, db: UserDb
) -> ServiceOut:
    member.require_owner()
    try:
        with db.begin_nested():
            row = db.execute(
                text(
                    "update services set"
                    " name = coalesce(:name, name),"
                    " duration_minutes = coalesce(:minutes, duration_minutes),"
                    " price_cents = case when :clear then null"
                    "   else coalesce(:price, price_cents) end,"
                    " active = coalesce(:active, active)"
                    " where tenant_id = :t and id = :id"
                    " returning id, name, duration_minutes, price_cents, active"
                ),
                {
                    "t": member.tenant_id,
                    "id": service_id,
                    "name": body.name,
                    "minutes": body.duration_minutes,
                    "price": body.price_cents,
                    "clear": body.clear_price,
                    "active": body.active,
                },
            ).one_or_none()
    except IntegrityError as exc:
        raise duplicate_name(exc) from exc
    if row is None:
        raise ApiError(404, "service-not-found", "Service not found")
    return ServiceOut.model_validate(row._asdict())


# ---------------------------------------------------------------- resources


class ResourceOut(BaseModel):
    id: uuid.UUID
    name: str
    active: bool


class ResourceCreate(BaseModel):
    name: ShortName


class ResourceUpdate(BaseModel):
    name: ShortName | None = None
    active: bool | None = None


@router.get("/resources")
def list_resources(member: CurrentMember, db: UserDb) -> list[ResourceOut]:
    rows = db.execute(
        text(
            "select id, name, active from resources where tenant_id = :t order by active desc, name"
        ),
        {"t": member.tenant_id},
    ).all()
    return [ResourceOut.model_validate(r._asdict()) for r in rows]


@router.post("/resources", status_code=status.HTTP_201_CREATED)
def create_resource(body: ResourceCreate, member: CurrentMember, db: UserDb) -> ResourceOut:
    member.require_owner()
    try:
        with db.begin_nested():
            row = db.execute(
                text(
                    "insert into resources (tenant_id, name) values (:t, :name)"
                    " returning id, name, active"
                ),
                {"t": member.tenant_id, "name": body.name},
            ).one()
    except IntegrityError as exc:
        raise duplicate_name(exc) from exc
    return ResourceOut.model_validate(row._asdict())


@router.patch("/resources/{resource_id}")
def update_resource(
    resource_id: uuid.UUID, body: ResourceUpdate, member: CurrentMember, db: UserDb
) -> ResourceOut:
    member.require_owner()
    try:
        with db.begin_nested():
            row = db.execute(
                text(
                    "update resources set name = coalesce(:name, name),"
                    " active = coalesce(:active, active)"
                    " where tenant_id = :t and id = :id returning id, name, active"
                ),
                {
                    "t": member.tenant_id,
                    "id": resource_id,
                    "name": body.name,
                    "active": body.active,
                },
            ).one_or_none()
    except IntegrityError as exc:
        raise duplicate_name(exc) from exc
    if row is None:
        raise ApiError(404, "resource-not-found", "Resource not found")
    return ResourceOut.model_validate(row._asdict())


# ------------------------------------------------------------ opening hours


class Interval(BaseModel):
    weekday: int = Field(ge=1, le=7, description="ISO weekday: 1 = Monday, 7 = Sunday")
    opens: time
    closes: time


class Week(BaseModel):
    intervals: list[Interval] = Field(max_length=28)


def read_week(db: Connection, tenant_id: uuid.UUID) -> list[OpeningInterval]:
    rows = db.execute(
        text(
            "select weekday, opens, closes from opening_hours"
            " where tenant_id = :t order by weekday, opens"
        ),
        {"t": tenant_id},
    ).all()
    return [OpeningInterval(r.weekday, r.opens, r.closes) for r in rows]


def week_out(intervals: list[OpeningInterval]) -> Week:
    return Week(
        intervals=[Interval(weekday=i.weekday, opens=i.opens, closes=i.closes) for i in intervals]
    )


@router.get("/opening-hours")
def get_opening_hours(member: CurrentMember, db: UserDb) -> Week:
    return week_out(read_week(db, member.tenant_id))


@router.put("/opening-hours")
def replace_opening_hours(body: Week, member: CurrentMember, db: UserDb) -> Week:
    """Replaces the whole week at once, so it is never half-saved."""
    member.require_owner()
    try:
        week = check_week(
            OpeningInterval(
                i.weekday,
                i.opens.replace(second=0, microsecond=0),
                i.closes.replace(second=0, microsecond=0),
            )
            for i in body.intervals
        )
    except InvalidOpeningHours as exc:
        raise ApiError(
            422, "invalid-opening-hours", "These opening hours are not valid", str(exc)
        ) from exc
    db.execute(text("delete from opening_hours where tenant_id = :t"), {"t": member.tenant_id})
    if week:
        db.execute(
            text(
                "insert into opening_hours (tenant_id, weekday, opens, closes)"
                " values (:t, :weekday, :opens, :closes)"
            ),
            [
                {"t": member.tenant_id, "weekday": i.weekday, "opens": i.opens, "closes": i.closes}
                for i in week
            ],
        )
    return week_out(week)


# -------------------------------------------------------------- availability


class SlotOut(BaseModel):
    start: datetime
    end: datetime
    resource_ids: list[uuid.UUID]


class Availability(BaseModel):
    timezone: str
    service_id: uuid.UUID
    slots: list[SlotOut]


@router.get("/availability")
def availability(
    member: CurrentMember,
    db: UserDb,
    service_id: uuid.UUID,
    from_: Annotated[
        date, Query(alias="from", description="First day, in the business's time zone")
    ],
    days: Annotated[int, Query(ge=1, le=MAX_DAYS)] = 7,
) -> Availability:
    """Free start times for a service. Bookings are subtracted once they exist (M4)."""
    service = db.execute(
        text("select duration_minutes from services where tenant_id = :t and id = :id and active"),
        {"t": member.tenant_id, "id": service_id},
    ).one_or_none()
    if service is None:
        raise ApiError(404, "service-not-found", "Service not found")

    tz_name = db.execute(
        text("select timezone from tenants where id = :t"), {"t": member.tenant_id}
    ).scalar_one()
    tz = ZoneInfo(tz_name)
    resource_ids = list(
        db.execute(
            text("select id from resources where tenant_id = :t and active order by name"),
            {"t": member.tenant_id},
        ).scalars()
    )

    slots = free_slots(
        opening_hours=read_week(db, member.tenant_id),
        resource_ids=resource_ids,
        duration=timedelta(minutes=service.duration_minutes),
        first_day=from_,
        days=days,
        tz=tz,
        now=datetime.now(UTC),
    )
    return Availability(
        timezone=tz_name,
        service_id=service_id,
        slots=[
            SlotOut(
                start=s.start.astimezone(tz),
                end=s.end.astimezone(tz),
                resource_ids=list(s.resource_ids),
            )
            for s in slots
        ],
    )
