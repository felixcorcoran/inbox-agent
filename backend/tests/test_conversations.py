import uuid
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from inbox_api.http import inbox
from inbox_api.settings import get_settings
from tests.conftest import Api

AsUser = Callable[[str], Api]


@pytest.fixture
def ana(as_user: AsUser) -> Api:
    return as_user("ana")


@pytest.fixture
def salon(ana: Api) -> str:
    return ana.create_tenant("Peluquería Ana")


@pytest.fixture
def key(ana: Api, salon: str) -> str:
    response = ana.client.put(
        f"/api/v1/tenants/{salon}/widget",
        json={"allowed_origins": ["https://peluqueria-ana.es/"]},
        headers=ana.headers,
    )
    assert response.status_code == 200, response.text
    return str(response.json()["public_key"])


class Customer:
    """Someone writing from the chat on the business's website."""

    def __init__(self, client: TestClient, ip: str = "203.0.113.7") -> None:
        self.client = client
        self.ip = ip
        self.token: str | None = None

    def open(self, key: str, body: str = "¿Tenéis hueco el jueves?", **extra: Any) -> Any:
        response = self.client.post(
            f"/api/v1/widget/{key}/threads",
            json={"name": "Lucía", "body": body, **extra},
            headers={"X-Forwarded-For": self.ip},
        )
        if response.status_code == 201:
            self.token = response.json()["token"]
        return response

    def write(self, body: str) -> Any:
        return self.client.post(
            "/api/v1/widget/thread/messages",
            json={"body": body},
            headers={"X-Thread-Token": self.token or "", "X-Forwarded-For": self.ip},
        )

    def read(self) -> Any:
        return self.client.get(
            "/api/v1/widget/thread", headers={"X-Thread-Token": self.token or ""}
        )


def jobs(owner_engine: Engine) -> list[Any]:
    with owner_engine.connect() as db:
        return list(db.execute(text("select kind, payload, status from jobs order by id")).all())


# ------------------------------------------------------------ the whole flow


def test_a_customer_writes_the_team_replies_and_the_customer_reads_it(
    client: TestClient, ana: Api, salon: str, key: str
) -> None:
    lucia = Customer(client)

    opened = lucia.open(key, email="lucia@example.com")
    inbox_page = ana.get(f"/tenants/{salon}/threads").json()
    thread = inbox_page["threads"][0]
    detail = ana.get(f"/tenants/{salon}/threads/{thread['id']}").json()
    replied = ana.post(
        f"/tenants/{salon}/threads/{thread['id']}/replies",
        {"id": str(uuid.uuid4()), "body": "Sí, a las 17:00.", "expected_version": 1},
    )
    seen = lucia.read().json()

    assert opened.status_code == 201
    assert thread["contact_name"] == "Lucía"
    assert thread["preview"] == "¿Tenéis hueco el jueves?"
    assert detail["contact_email"] == "lucia@example.com"
    assert replied.status_code == 201
    assert replied.json()["status"] == "answered"
    assert replied.json()["messages"][-1]["author_name"] == "Ana"
    assert seen["business_name"] == "Peluquería Ana"
    assert [(m["direction"], m["body"]) for m in seen["messages"]] == [
        ("inbound", "¿Tenéis hueco el jueves?"),
        ("outbound", "Sí, a las 17:00."),
    ]
    # The customer never sees who in the team wrote.
    assert "author_name" not in seen["messages"][1]
    assert ana.get(f"/tenants/{salon}/threads").json()["threads"] == []
    assert len(ana.get(f"/tenants/{salon}/threads?status=answered").json()["threads"]) == 1


def test_owners_are_emailed_about_new_conversations_and_customers_about_replies(
    client: TestClient, ana: Api, salon: str, key: str, owner_engine: Engine
) -> None:
    Customer(client).open(key, email="lucia@example.com")
    thread_id = ana.get(f"/tenants/{salon}/threads").json()["threads"][0]["id"]
    ana.post(
        f"/tenants/{salon}/threads/{thread_id}/replies",
        {"id": str(uuid.uuid4()), "body": "Sí, a las 17:00.", "expected_version": 1},
    )

    sent = jobs(owner_engine)

    assert [(j.payload["to"], j.status) for j in sent] == [
        ("ana@example.com", "done"),  # drained right after the response
        ("lucia@example.com", "done"),
    ]
    assert f"/app/{salon}/bandeja/{thread_id}" in sent[0].payload["text"]
    assert "Sí, a las 17:00." in sent[1].payload["text"]


def test_without_an_email_the_customer_only_reads_the_reply_in_the_chat(
    client: TestClient, ana: Api, salon: str, key: str, owner_engine: Engine
) -> None:
    Customer(client).open(key)
    thread_id = ana.get(f"/tenants/{salon}/threads").json()["threads"][0]["id"]
    ana.post(
        f"/tenants/{salon}/threads/{thread_id}/replies",
        {"id": str(uuid.uuid4()), "body": "Hola", "expected_version": 1},
    )

    assert [j.payload["to"] for j in jobs(owner_engine)] == ["ana@example.com"]


def test_demo_businesses_never_send_email(
    client: TestClient, salon: str, key: str, owner_engine: Engine
) -> None:
    with owner_engine.begin() as db:
        db.execute(text("update tenants set is_demo = true, expires_at = now() + interval '1 day'"))

    Customer(client).open(key, email="lucia@example.com")

    assert jobs(owner_engine) == []


# ------------------------------------------------------------------ replies


def test_a_reply_written_before_the_customers_new_message_is_refused(
    client: TestClient, ana: Api, salon: str, key: str
) -> None:
    lucia = Customer(client)
    lucia.open(key)
    thread_id = ana.get(f"/tenants/{salon}/threads").json()["threads"][0]["id"]

    lucia.write("Mejor el viernes")
    stale = ana.post(
        f"/tenants/{salon}/threads/{thread_id}/replies",
        {"id": str(uuid.uuid4()), "body": "Sí, el jueves", "expected_version": 1},
    )
    detail = ana.get(f"/tenants/{salon}/threads/{thread_id}").json()

    assert stale.status_code == 409
    assert stale.json()["type"] == "thread-changed"
    assert detail["version"] == 2
    assert [m["direction"] for m in detail["messages"]] == ["inbound", "inbound"]


def test_a_retried_reply_is_saved_once(client: TestClient, ana: Api, salon: str, key: str) -> None:
    lucia = Customer(client)
    lucia.open(key)
    thread_id = ana.get(f"/tenants/{salon}/threads").json()["threads"][0]["id"]
    reply = {"id": str(uuid.uuid4()), "body": "Hola", "expected_version": 1}

    first = ana.post(f"/tenants/{salon}/threads/{thread_id}/replies", reply)
    lucia.write("Gracias")  # the version moves on
    retry = ana.post(f"/tenants/{salon}/threads/{thread_id}/replies", reply)

    assert (first.status_code, retry.status_code) == (201, 201)
    assert [m["body"] for m in retry.json()["messages"]] == ["¿Tenéis hueco el jueves?",
                                                             "Hola", "Gracias"]  # fmt: skip


def test_staff_reply_too(
    client: TestClient, ana: Api, salon: str, key: str, as_user: AsUser
) -> None:
    bea = as_user("bea")
    bea.post("/invitations:accept", {"token": ana.invite(salon)})
    Customer(client).open(key)
    thread_id = bea.get(f"/tenants/{salon}/threads").json()["threads"][0]["id"]

    response = bea.post(
        f"/tenants/{salon}/threads/{thread_id}/replies",
        {"id": str(uuid.uuid4()), "body": "Hola, soy Bea", "expected_version": 1},
    )

    assert response.status_code == 201
    assert response.json()["messages"][-1]["author_name"] == "Bea"


def test_closing_and_reopening(client: TestClient, ana: Api, salon: str, key: str) -> None:
    lucia = Customer(client)
    lucia.open(key)
    thread_id = ana.get(f"/tenants/{salon}/threads").json()["threads"][0]["id"]

    closed = ana.patch(f"/tenants/{salon}/threads/{thread_id}", {"status": "closed"}).json()
    reopened = ana.patch(f"/tenants/{salon}/threads/{thread_id}", {"status": "open"}).json()
    ana.patch(f"/tenants/{salon}/threads/{thread_id}", {"status": "closed"})
    lucia.write("¿Hola?")  # a closed conversation opens again when the customer writes

    assert closed["status"] == "closed"
    assert reopened["status"] == "open"
    assert ana.get(f"/tenants/{salon}/threads/{thread_id}").json()["status"] == "open"


def test_the_inbox_pages_by_latest_activity(
    client: TestClient, ana: Api, salon: str, key: str
) -> None:
    for n in range(33):
        Customer(client, ip=f"198.51.100.{n}").open(key, body=f"Mensaje {n}")

    first = ana.get(f"/tenants/{salon}/threads").json()
    second = ana.get(f"/tenants/{salon}/threads?before={first['next_before']}").json()

    assert len(first["threads"]) == 30
    assert first["threads"][0]["preview"] == "Mensaje 32"
    assert [t["preview"] for t in second["threads"]] == ["Mensaje 2", "Mensaje 1", "Mensaje 0"]
    assert second["next_before"] is None


# ------------------------------------------------------------- the widget


def test_the_widget_needs_a_valid_active_key(
    client: TestClient, ana: Api, salon: str, key: str
) -> None:
    info = client.get(f"/api/v1/widget/{key}").json()
    ana.client.put(
        f"/api/v1/tenants/{salon}/widget",
        json={"allowed_origins": [], "active": False},
        headers=ana.headers,
    )

    assert info == {
        "business_name": "Peluquería Ana",
        "allowed_origins": ["https://peluqueria-ana.es"],
    }
    assert client.get(f"/api/v1/widget/{key}").status_code == 404
    assert Customer(client).open(key).status_code == 404
    assert client.get("/api/v1/widget/w_" + "x" * 24).status_code == 404
    assert client.get("/api/v1/widget/not-a-key").status_code == 422


def test_a_new_key_retires_the_old_one_but_keeps_conversations(
    client: TestClient, ana: Api, salon: str, key: str
) -> None:
    lucia = Customer(client)
    lucia.open(key)

    rotated = ana.post(f"/tenants/{salon}/widget:rotate-key").json()

    assert rotated["public_key"] != key
    assert client.get(f"/api/v1/widget/{key}").status_code == 404
    assert client.get(f"/api/v1/widget/{rotated['public_key']}").status_code == 200
    assert lucia.read().status_code == 200


@pytest.mark.parametrize(
    "origin",
    ["peluqueria.es", "http://peluqueria.es", "https://peluqueria.es/reservas", "ftp://x.es",
     "https://user@peluqueria.es"],
)  # fmt: skip
def test_only_plain_website_addresses_are_accepted(ana: Api, salon: str, origin: str) -> None:
    response = ana.client.put(
        f"/api/v1/tenants/{salon}/widget",
        json={"allowed_origins": [origin]},
        headers=ana.headers,
    )

    assert response.status_code == 422


def test_only_owners_set_up_the_widget(ana: Api, salon: str, key: str, as_user: AsUser) -> None:
    bea = as_user("bea")
    bea.post("/invitations:accept", {"token": ana.invite(salon)})

    assert bea.get(f"/tenants/{salon}/widget").status_code == 200
    assert bea.post(f"/tenants/{salon}/widget:rotate-key").status_code == 403


def test_conversation_tokens_are_required_and_checked(client: TestClient, key: str) -> None:
    lucia = Customer(client)
    lucia.open(key)

    assert client.get("/api/v1/widget/thread").status_code == 401
    wrong = client.get("/api/v1/widget/thread", headers={"X-Thread-Token": "x" * 43})
    assert wrong.status_code == 404
    assert lucia.read().status_code == 200


def test_one_address_cannot_open_more_than_ten_conversations_an_hour(
    client: TestClient, key: str
) -> None:
    statuses = [Customer(client, ip="192.0.2.1").open(key).status_code for _ in range(11)]
    other = Customer(client, ip="192.0.2.2").open(key)

    assert statuses == [201] * 10 + [429]
    assert other.status_code == 201


def test_ips_are_stored_only_as_hashes(client: TestClient, key: str, owner_engine: Engine) -> None:
    Customer(client, ip="192.0.2.99").open(key)

    with owner_engine.connect() as db:
        scopes = list(db.execute(text("select scope from usage_counters")).scalars())

    assert scopes and not any("192.0.2.99" in scope for scope in scopes)


# --------------------------------------------------------- live updates


def test_the_event_stream_announces_changes(
    client: TestClient, ana: Api, salon: str, key: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(inbox, "STREAM_SECONDS", 0.05)
    monkeypatch.setattr(inbox, "POLL_SECONDS", 0.01)
    Customer(client).open(key)

    response = client.get(f"/api/v1/tenants/{salon}/events", headers=ana.headers)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "no-transform" in response.headers["cache-control"]  # or proxies gzip-buffer it
    assert "event: inbox.changed" in response.text


def test_outsiders_get_no_event_stream(client: TestClient, salon: str, as_user: AsUser) -> None:
    response = client.get(f"/api/v1/tenants/{salon}/events", headers=as_user("bea").headers)

    assert response.status_code == 404


# ---------------------------------------------------------- internal drain


def test_the_drain_endpoint_needs_its_token(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert client.post("/api/v1/internal/jobs:drain").status_code == 404  # not configured

    monkeypatch.setattr(get_settings(), "internal_token", "s3cret-token")
    wrong = client.post("/api/v1/internal/jobs:drain", headers={"Authorization": "Bearer nope"})
    right = client.post(
        "/api/v1/internal/jobs:drain", headers={"Authorization": "Bearer s3cret-token"}
    )

    assert wrong.status_code == 401
    assert right.status_code == 200
    assert right.json()["done"] == 0
