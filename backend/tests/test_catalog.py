from collections.abc import Callable
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from tests.conftest import Api

AsUser = Callable[[str], Api]

# A Monday far enough ahead that "at least an hour from now" never interferes.
MONDAY = date(2030, 1, 7)
MADRID = ZoneInfo("Europe/Madrid")


@pytest.fixture
def ana(as_user: AsUser) -> Api:
    return as_user("ana")


@pytest.fixture
def salon(ana: Api) -> str:
    return ana.create_tenant("Peluquería Ana")


def week(*intervals: tuple[int, str, str]) -> dict[str, object]:
    return {"intervals": [{"weekday": d, "opens": o, "closes": c} for d, o, c in intervals]}


# ---------------------------------------------------------------- services


def test_owners_manage_services_and_prices_can_be_on_request(ana: Api, salon: str) -> None:
    cut = ana.post(f"/tenants/{salon}/services", {"name": "Corte", "duration_minutes": 45,
                                                  "price_cents": 1800}).json()  # fmt: skip
    dye = ana.post(f"/tenants/{salon}/services", {"name": "Tinte", "duration_minutes": 90}).json()

    assert cut["price_cents"] == 1800
    assert dye["price_cents"] is None

    cheaper = ana.patch(f"/tenants/{salon}/services/{cut['id']}", {"price_cents": 1500}).json()
    on_request = ana.patch(f"/tenants/{salon}/services/{cut['id']}", {"clear_price": True}).json()
    archived = ana.patch(f"/tenants/{salon}/services/{dye['id']}", {"active": False}).json()

    assert cheaper["price_cents"] == 1500
    assert on_request["price_cents"] is None
    assert on_request["duration_minutes"] == 45
    assert archived["active"] is False
    names = [(s["name"], s["active"]) for s in ana.get(f"/tenants/{salon}/services").json()]
    assert names == [("Corte", True), ("Tinte", False)]


@pytest.mark.parametrize(
    "body",
    [
        {"name": "Corte", "duration_minutes": 7},  # not a multiple of 5
        {"name": "Corte", "duration_minutes": 0},
        {"name": "Corte", "duration_minutes": 485},
        {"name": " ", "duration_minutes": 30},
        {"name": "Corte", "duration_minutes": 30, "price_cents": -1},
    ],
)
def test_impossible_services_are_rejected(ana: Api, salon: str, body: dict[str, object]) -> None:
    assert ana.post(f"/tenants/{salon}/services", body).status_code == 422


def test_service_names_are_unique_per_business(ana: Api, salon: str) -> None:
    ana.post(f"/tenants/{salon}/services", {"name": "Corte", "duration_minutes": 30})

    response = ana.post(f"/tenants/{salon}/services", {"name": "Corte", "duration_minutes": 45})

    assert response.status_code == 409
    assert response.json()["type"] == "name-taken"


def test_staff_can_read_but_not_change_the_catalog(ana: Api, salon: str, as_user: AsUser) -> None:
    bea = as_user("bea")
    bea.post("/invitations:accept", {"token": ana.invite(salon)})
    service = ana.post(f"/tenants/{salon}/services", {"name": "Corte", "duration_minutes": 30})

    assert bea.get(f"/tenants/{salon}/services").status_code == 200
    assert bea.get(f"/tenants/{salon}/opening-hours").status_code == 200
    for response in (
        bea.post(f"/tenants/{salon}/services", {"name": "Otro", "duration_minutes": 30}),
        bea.patch(f"/tenants/{salon}/services/{service.json()['id']}", {"active": False}),
        bea.post(f"/tenants/{salon}/resources", {"name": "Bea"}),
        bea.client.put(f"/api/v1/tenants/{salon}/opening-hours", json=week(), headers=bea.headers),
    ):
        assert response.status_code == 403, response.text


# ---------------------------------------------------------------- resources


def test_owners_manage_resources(ana: Api, salon: str) -> None:
    chair = ana.post(f"/tenants/{salon}/resources", {"name": "Sillón 1"}).json()

    renamed = ana.patch(f"/tenants/{salon}/resources/{chair['id']}", {"name": "Ana"}).json()
    duplicate = ana.post(f"/tenants/{salon}/resources", {"name": "Ana"})

    assert renamed == {"id": chair["id"], "name": "Ana", "active": True}
    assert duplicate.status_code == 409


# ------------------------------------------------------------ opening hours


def put_week(ana: Api, salon: str, body: dict[str, object]) -> object:
    return ana.client.put(f"/api/v1/tenants/{salon}/opening-hours", json=body, headers=ana.headers)


def test_the_week_is_replaced_as_a_whole(ana: Api, salon: str) -> None:
    put_week(ana, salon, week((1, "10:00", "14:00"), (2, "10:00", "14:00")))

    response = put_week(ana, salon, week((1, "17:00", "20:00"), (1, "10:00", "14:00")))

    assert response.status_code == 200  # type: ignore[attr-defined]
    assert ana.get(f"/tenants/{salon}/opening-hours").json() == week(
        (1, "10:00:00", "14:00:00"), (1, "17:00:00", "20:00:00")
    )


def test_overlapping_hours_are_rejected_and_nothing_changes(ana: Api, salon: str) -> None:
    put_week(ana, salon, week((1, "10:00", "14:00")))

    response = put_week(ana, salon, week((1, "10:00", "14:00"), (1, "13:00", "18:00")))

    assert response.status_code == 422  # type: ignore[attr-defined]
    assert response.json()["type"] == "invalid-opening-hours"  # type: ignore[attr-defined]
    assert len(ana.get(f"/tenants/{salon}/opening-hours").json()["intervals"]) == 1


# -------------------------------------------------------------- availability


@pytest.fixture
def open_salon(ana: Api, salon: str) -> dict[str, str]:
    """Monday 10-14 and 17-20, two chairs, a 45-minute cut."""
    put_week(ana, salon, week((1, "10:00", "14:00"), (1, "17:00", "20:00")))
    ana.post(f"/tenants/{salon}/resources", {"name": "Ana"})
    ana.post(f"/tenants/{salon}/resources", {"name": "Bea"})
    cut = ana.post(f"/tenants/{salon}/services", {"name": "Corte", "duration_minutes": 45})
    return {"tenant": salon, "service": cut.json()["id"]}


def test_availability_lists_slots_in_the_business_time_zone(
    ana: Api, open_salon: dict[str, str]
) -> None:
    response = ana.get(
        f"/tenants/{open_salon['tenant']}/availability"
        f"?service_id={open_salon['service']}&from={MONDAY}&days=1"
    )

    assert response.status_code == 200
    body = response.json()
    assert body["timezone"] == "Europe/Madrid"
    starts = [datetime.fromisoformat(s["start"]) for s in body["slots"]]
    assert starts[0] == datetime(2030, 1, 7, 10, 0, tzinfo=MADRID)
    assert starts[-1] == datetime(2030, 1, 7, 19, 15, tzinfo=MADRID)
    assert len(body["slots"]) == 14 + 10  # 10:00-13:15 and 17:00-19:15, every 15 minutes
    first = body["slots"][0]
    assert datetime.fromisoformat(first["end"]) - starts[0] == timedelta(minutes=45)
    assert len(first["resource_ids"]) == 2


def test_the_business_time_zone_moves_the_slots(ana: Api, open_salon: dict[str, str]) -> None:
    tenant = ana.patch(f"/tenants/{open_salon['tenant']}", {"timezone": "Atlantic/Canary"})
    body = ana.get(
        f"/tenants/{open_salon['tenant']}/availability"
        f"?service_id={open_salon['service']}&from={MONDAY}&days=1"
    ).json()

    assert tenant.json()["timezone"] == "Atlantic/Canary"
    assert body["slots"][0]["start"] == "2030-01-07T10:00:00Z"  # Canary time is UTC in winter


def test_unknown_time_zones_are_rejected(ana: Api, salon: str) -> None:
    assert ana.patch(f"/tenants/{salon}", {"timezone": "Mars/Olympus"}).status_code == 422


def test_archived_resources_and_services_are_left_out(ana: Api, open_salon: dict[str, str]) -> None:
    tenant, service = open_salon["tenant"], open_salon["service"]
    bea = next(r for r in ana.get(f"/tenants/{tenant}/resources").json() if r["name"] == "Bea")
    ana.patch(f"/tenants/{tenant}/resources/{bea['id']}", {"active": False})

    slots = ana.get(
        f"/tenants/{tenant}/availability?service_id={service}&from={MONDAY}&days=1"
    ).json()["slots"]
    ana.patch(f"/tenants/{tenant}/services/{service}", {"active": False})
    archived = ana.get(f"/tenants/{tenant}/availability?service_id={service}&from={MONDAY}")

    assert all(s["resource_ids"] == [slots[0]["resource_ids"][0]] for s in slots)
    assert bea["id"] not in slots[0]["resource_ids"]
    assert archived.status_code == 404
    assert archived.json()["type"] == "service-not-found"


def test_at_most_fourteen_days_per_request(ana: Api, open_salon: dict[str, str]) -> None:
    response = ana.get(
        f"/tenants/{open_salon['tenant']}/availability"
        f"?service_id={open_salon['service']}&from={MONDAY}&days=15"
    )

    assert response.status_code == 422


def test_a_business_without_hours_has_no_slots(ana: Api, salon: str) -> None:
    cut = ana.post(f"/tenants/{salon}/services", {"name": "Corte", "duration_minutes": 30}).json()
    ana.post(f"/tenants/{salon}/resources", {"name": "Ana"})

    body = ana.get(f"/tenants/{salon}/availability?service_id={cut['id']}&from={MONDAY}").json()

    assert body["slots"] == []
