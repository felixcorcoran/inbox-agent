from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from inbox_api import demo, drafts
from inbox_api.agent.fake import ScriptedProvider, receptionist
from inbox_api.settings import get_settings
from tests.conftest import Api, MakeToken
from tests.test_conversations import Customer


@pytest.fixture
def visitor(client: TestClient, make_token: MakeToken) -> Callable[[str], Api]:
    """A demo visitor: an anonymous Better Auth user."""
    return lambda user_id: Api(
        client,
        make_token(user_id, is_anonymous=True, name="Visitante de la demo",
                   email=f"{user_id}@anon.example"),
    )  # fmt: skip


@pytest.fixture
def model() -> Iterator[ScriptedProvider]:
    provider = ScriptedProvider(receptionist)
    drafts.use_provider(provider)
    yield provider
    drafts.use_provider(None)


def open_sandbox(api: Api, ip: str = "203.0.113.50") -> dict[str, str]:
    response = api.client.post(
        "/api/v1/demo/sandboxes", headers={**api.headers, "X-Forwarded-For": ip}
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


def test_a_visitor_gets_a_ready_to_use_sandbox(
    visitor: Callable[[str], Api], model: ScriptedProvider
) -> None:
    guest = visitor("guest-1")

    sandbox = open_sandbox(guest)
    tenant = sandbox["tenant_id"]
    summary = guest.get(f"/tenants/{tenant}").json()

    assert summary["is_demo"] is True
    assert summary["role"] == "owner"
    assert summary["name"] == demo.NAME
    assert summary["expires_at"] is not None
    assert len(guest.get(f"/tenants/{tenant}/services").json()) == len(demo.SERVICES)
    assert len(guest.get(f"/tenants/{tenant}/resources").json()) == len(demo.RESOURCES)
    assert len(guest.get(f"/tenants/{tenant}/opening-hours").json()["intervals"]) == len(demo.HOURS)
    notes = guest.get(f"/tenants/{tenant}/knowledge/documents").json()
    assert {n["status"] for n in notes} == {"ready"}  # embedded right after the response
    assert guest.get(f"/tenants/{tenant}/widget").json()["public_key"] == sandbox["widget_key"]


def test_coming_back_finds_the_same_sandbox(visitor: Callable[[str], Api]) -> None:
    guest = visitor("guest-1")

    assert open_sandbox(guest) == open_sandbox(guest)
    assert len(guest.get("/me").json()["tenants"]) == 1


def test_the_demo_chat_answers_on_its_own_and_books_when_the_customer_agrees(
    client: TestClient,
    visitor: Callable[[str], Api],
    model: ScriptedProvider,
    owner_engine: Engine,
) -> None:
    guest = visitor("guest-1")
    sandbox = open_sandbox(guest)
    lucia = Customer(client)

    lucia.open(sandbox["widget_key"], email="lucia@example.com")
    offer = lucia.read().json()["messages"][-1]

    assert offer["direction"] == "outbound"
    assert offer["body"].startswith("¡Hola! Corte de pelo cuesta 18 €. Tenemos libre")
    assert bookings(owner_engine) == 0  # offering times books nothing

    lucia.write("Sí, perfecto")
    booked = lucia.read().json()["messages"][-1]

    assert booked["body"].endswith("Ya tienes la cita reservada.")
    assert bookings(owner_engine) == 1
    with owner_engine.connect() as db:
        sent_email = db.execute(text("select count(*) from jobs where kind = 'send_email'"))
        assert sent_email.scalar_one() == 0  # demo businesses never email


def bookings(owner_engine: Engine) -> int:
    with owner_engine.connect() as db:
        return int(db.execute(text("select count(*) from bookings")).scalar_one())


def test_demo_visitors_cannot_create_real_businesses_or_join_teams(
    visitor: Callable[[str], Api], as_user: Callable[[str], Api]
) -> None:
    guest = visitor("guest-1")
    ana = as_user("ana")
    token = ana.invite(ana.create_tenant())

    created = guest.post("/tenants", {"name": "Mi negocio"})
    joined = guest.post("/invitations:accept", {"token": token})

    assert created.status_code == 403
    assert created.json()["type"] == "account-required"
    assert joined.status_code == 403


def test_when_too_many_sandboxes_are_alive_the_oldest_is_recycled(
    visitor: Callable[[str], Api], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "demo_max_live", 2)
    first, second, third = visitor("g1"), visitor("g2"), visitor("g3")
    oldest = open_sandbox(first)["tenant_id"]
    open_sandbox(second)

    open_sandbox(third)

    assert first.get(f"/tenants/{oldest}").status_code == 404
    assert len(second.get("/me").json()["tenants"]) == 1


def test_expired_sandboxes_and_their_visitors_are_deleted(
    client: TestClient,
    visitor: Callable[[str], Api],
    owner_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guest = visitor("guest-old")
    tenant = open_sandbox(guest)["tenant_id"]
    with owner_engine.begin() as db:
        db.execute(
            text(
                'insert into auth."user" (id, name, email, "emailVerified", "isAnonymous",'
                " \"createdAt\") values ('guest-old', 'V', 'v@anon.example', false, true,"
                " now() - interval '2 days')"
            )
        )
        db.execute(
            text("update tenants set expires_at = now() - interval '1 minute' where id = :t"),
            {"t": tenant},
        )
    monkeypatch.setattr(get_settings(), "internal_token", "s3cret-token")

    drained = client.post(
        "/api/v1/internal/jobs:drain", headers={"Authorization": "Bearer s3cret-token"}
    )

    assert drained.json()["expired_demos"] == 1
    with owner_engine.connect() as db:
        assert (
            db.execute(text("select count(*) from tenants where id = :t"), {"t": tenant}).scalar()
            == 0
        )
        assert (
            db.execute(text("select count(*) from auth.\"user\" where id = 'guest-old'")).scalar()
            == 0
        )


def test_an_expired_sandbox_with_bookings_is_deleted_too(
    client: TestClient,
    visitor: Callable[[str], Api],
    model: ScriptedProvider,
    owner_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A used sandbox has drafts, messages sent from them and a booking: deleting
    # its tenant once failed on the bookings' foreign keys (migration 0009).
    guest = visitor("guest-1")
    sandbox = open_sandbox(guest)
    lucia = Customer(client)
    lucia.open(sandbox["widget_key"], email="lucia@example.com")
    lucia.write("Sí, perfecto")
    assert bookings(owner_engine) == 1
    with owner_engine.begin() as db:
        db.execute(
            text("update tenants set expires_at = now() - interval '1 minute' where id = :t"),
            {"t": sandbox["tenant_id"]},
        )
    monkeypatch.setattr(get_settings(), "internal_token", "s3cret-token")

    drained = client.post(
        "/api/v1/internal/jobs:drain", headers={"Authorization": "Bearer s3cret-token"}
    )

    assert drained.status_code == 200, drained.text
    assert drained.json()["expired_demos"] == 1
    assert bookings(owner_engine) == 0


def test_a_service_with_bookings_still_cannot_be_deleted(
    client: TestClient,
    visitor: Callable[[str], Api],
    model: ScriptedProvider,
    owner_engine: Engine,
) -> None:
    guest = visitor("guest-1")
    sandbox = open_sandbox(guest)
    lucia = Customer(client)
    lucia.open(sandbox["widget_key"], email="lucia@example.com")
    lucia.write("Sí, perfecto")

    # Checked at commit now, but still checked.
    with pytest.raises(Exception, match="bookings_tenant_id_service_id_fkey"):
        with owner_engine.begin() as db:
            db.execute(text("delete from services where id in (select service_id from bookings)"))
    assert bookings(owner_engine) == 1


def test_one_address_opens_at_most_five_sandboxes_an_hour(visitor: Callable[[str], Api]) -> None:
    statuses = [
        visitor(f"g{n}")
        .client.post(
            "/api/v1/demo/sandboxes",
            headers={**visitor(f"g{n}").headers, "X-Forwarded-For": "192.0.2.77"},
        )
        .status_code
        for n in range(6)
    ]

    assert statuses == [201] * 5 + [429]


def test_demos_have_their_own_smaller_assistant_budget(
    client: TestClient,
    visitor: Callable[[str], Api],
    model: ScriptedProvider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "agent_runs_per_demo_per_day", 0)
    guest = visitor("guest-1")
    sandbox = open_sandbox(guest)

    Customer(client).open(sandbox["widget_key"])
    thread_id = guest.get(f"/tenants/{sandbox['tenant_id']}/threads").json()["threads"][0]["id"]

    assert guest.get(f"/tenants/{sandbox['tenant_id']}/threads/{thread_id}").json()["draft"] is None
