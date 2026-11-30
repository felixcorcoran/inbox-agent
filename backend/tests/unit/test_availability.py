import uuid
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from inbox_api.domain.availability import (
    Busy,
    InvalidOpeningHours,
    OpeningInterval,
    Slot,
    check_week,
    free_slots,
)

MADRID = ZoneInfo("Europe/Madrid")
ANA, BEA = uuid.uuid4(), uuid.uuid4()
MONDAY = date(2026, 12, 7)
LONG_AGO = datetime(2026, 1, 1, tzinfo=UTC)


def at(day: date, hh_mm: str) -> datetime:
    return datetime.combine(day, time.fromisoformat(hh_mm), tzinfo=MADRID)


def hours(weekday: int, opens: str, closes: str) -> OpeningInterval:
    return OpeningInterval(weekday, time.fromisoformat(opens), time.fromisoformat(closes))


def starts(slots: list[Slot]) -> list[str]:
    return [s.start.astimezone(MADRID).strftime("%a %H:%M") for s in slots]


def slots(**overrides: object) -> list[Slot]:
    arguments: dict[str, object] = {
        "opening_hours": [hours(1, "10:00", "11:00")],
        "resource_ids": [ANA],
        "duration": timedelta(minutes=30),
        "first_day": MONDAY,
        "days": 1,
        "tz": MADRID,
        "now": LONG_AGO,
    }
    arguments.update(overrides)
    return free_slots(**arguments)  # type: ignore[arg-type]


# --------------------------------------------------------------- the basics


def test_slots_start_every_15_minutes_and_end_by_closing_time() -> None:
    assert starts(slots()) == ["Mon 10:00", "Mon 10:15", "Mon 10:30"]


def test_a_service_longer_than_the_opening_gets_no_slots() -> None:
    assert slots(duration=timedelta(minutes=90)) == []


def test_split_days_offer_both_halves_and_nothing_in_between() -> None:
    result = slots(
        opening_hours=[hours(1, "10:00", "11:00"), hours(1, "17:00", "18:00")],
        duration=timedelta(minutes=45),
    )

    assert starts(result) == ["Mon 10:00", "Mon 10:15", "Mon 17:00", "Mon 17:15"]


def test_closed_days_have_no_slots() -> None:
    result = slots(opening_hours=[hours(2, "10:00", "11:00")], days=7)

    assert {s.start.astimezone(MADRID).date() for s in result} == {date(2026, 12, 8)}


def test_slots_are_instants_in_the_business_time_zone() -> None:
    first = slots()[0]

    assert first.start == at(MONDAY, "10:00")
    assert first.start.astimezone(UTC).hour == 9  # Madrid is UTC+1 in winter
    assert first.end - first.start == timedelta(minutes=30)


# ------------------------------------------------------------------ "now"


def test_nothing_is_offered_sooner_than_an_hour_from_now() -> None:
    now = at(MONDAY, "09:20")  # earliest bookable: 10:20

    assert starts(slots(now=now)) == ["Mon 10:30"]


def test_the_past_is_never_offered() -> None:
    assert slots(now=at(MONDAY, "12:00")) == []


def test_now_must_carry_a_time_zone() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        slots(now=datetime(2026, 12, 7, 9, 0))


# ------------------------------------------------------------- resources


def test_a_slot_lists_every_resource_free_for_its_whole_length() -> None:
    busy = [Busy(ANA, at(MONDAY, "10:15"), at(MONDAY, "10:45"))]

    result = slots(resource_ids=[ANA, BEA], busy=busy)

    assert [(starts([s])[0], s.resource_ids) for s in result] == [
        ("Mon 10:00", (BEA,)),
        ("Mon 10:15", (BEA,)),
        ("Mon 10:30", (BEA,)),
    ]


def test_a_slot_can_start_exactly_when_a_booking_ends() -> None:
    busy = [Busy(ANA, at(MONDAY, "10:00"), at(MONDAY, "10:30"))]

    assert starts(slots(busy=busy)) == ["Mon 10:30"]


def test_when_everyone_is_busy_there_is_no_slot() -> None:
    busy = [Busy(ANA, at(MONDAY, "09:00"), at(MONDAY, "12:00"))]

    assert slots(busy=busy) == []


def test_without_resources_there_are_no_slots() -> None:
    assert slots(resource_ids=[]) == []


# --------------------------------------------------- clock changes (Madrid)


def test_on_the_night_clocks_go_forward_times_in_the_gap_do_not_exist() -> None:
    # 28 March 2027: at 02:00 clocks jump to 03:00.
    sunday = date(2027, 3, 28)
    result = slots(
        opening_hours=[hours(7, "01:30", "03:30")],
        duration=timedelta(minutes=30),
        first_day=sunday,
    )

    assert [
        (s.start.astimezone(MADRID).strftime("%H:%M"), s.end.astimezone(MADRID).strftime("%H:%M"))
        for s in result
    ] == [
        ("01:30", "03:00"),  # 30 real minutes: the clock jumps at 02:00
        ("01:45", "03:15"),
        # 02:00, 02:15, 02:30 and 02:45 never happen that night.
        ("03:00", "03:30"),
    ]


def test_on_the_night_clocks_go_back_a_slot_lasts_its_real_length() -> None:
    # 31 October 2027: at 03:00 clocks go back to 02:00.
    sunday = date(2027, 10, 31)
    result = slots(
        opening_hours=[hours(7, "01:00", "04:00")],
        duration=timedelta(minutes=60),
        first_day=sunday,
    )

    assert all(s.end - s.start == timedelta(minutes=60) for s in result)
    # 01:00 to 04:00 on the wall is four real hours that night. Times between
    # 02:00 and 03:00 happen twice; only the first is offered.
    assert [s.start.astimezone(MADRID).strftime("%H:%M") for s in result] == [
        "01:00", "01:15", "01:30", "01:45", "02:00", "02:15", "02:30", "02:45", "03:00",
    ]  # fmt: skip
    assert result[-1].end == datetime.combine(sunday, time(4), tzinfo=MADRID)


def test_daytime_hours_are_unaffected_by_the_clock_change() -> None:
    sunday = date(2027, 3, 28)
    result = slots(opening_hours=[hours(7, "10:00", "11:00")], first_day=sunday)

    assert starts(result) == ["Sun 10:00", "Sun 10:15", "Sun 10:30"]
    assert result[0].start.astimezone(UTC).hour == 8  # summer time: UTC+2


# ------------------------------------------------------------- the week


def test_back_to_back_intervals_are_fine() -> None:
    week = check_week([hours(1, "14:00", "18:00"), hours(1, "10:00", "14:00")])

    assert [i.opens for i in week] == [time(10), time(14)]


@pytest.mark.parametrize(
    ("week", "message"),
    [
        ([hours(1, "10:00", "14:00"), hours(1, "13:00", "18:00")], "overlaps"),
        ([hours(1, "10:00", "10:00")], "must be before"),
        ([hours(1, "18:00", "10:00")], "must be before"),
        ([hours(8, "10:00", "11:00")], "between 1 and 7"),
    ],
)
def test_impossible_weeks_are_rejected(week: list[OpeningInterval], message: str) -> None:
    with pytest.raises(InvalidOpeningHours, match=message):
        check_week(week)


def test_at_most_two_weeks_per_call() -> None:
    with pytest.raises(ValueError, match="between 1 and 14"):
        slots(days=15)
