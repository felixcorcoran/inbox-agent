"""The assistant end to end against a real Postgres, with a scripted model."""

import json
import uuid
from collections.abc import Callable, Iterator
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from inbox_api import drafts
from inbox_api.agent.fake import ScriptedProvider, call, turn
from inbox_api.agent.provider import AssistantTurn, Message, ModelUnavailable, QuotaExhausted
from inbox_api.agent.tools import preloaded_services
from inbox_api.settings import get_settings
from tests.conftest import Api
from tests.test_conversations import Customer

AsUser = Callable[[str], Api]
MONDAY = date(2030, 1, 7)
MADRID = ZoneInfo("Europe/Madrid")


def tool_results(messages: list[Message]) -> dict[str, Any]:
    """The latest result of each tool in the conversation so far."""
    names = {
        c["id"]: c["function"]["name"]
        for m in messages
        if m["role"] == "assistant"
        for c in m.get("tool_calls") or []
    }
    return {
        names[m["tool_call_id"]]: json.loads(m["content"]) for m in messages if m["role"] == "tool"
    }


def receptionist(
    reply: str | None = None, **submit: Any
) -> Callable[[list[Message]], AssistantTurn]:
    """A model that takes the first service, checks Monday, proposes the first slot and submits."""

    def next_turn(messages: list[Message]) -> AssistantTurn:
        seen = tool_results(messages)
        service = preloaded_services(messages)[0]["id"]
        if "check_availability" not in seen:
            return turn(call("check_availability", service_id=service, day=str(MONDAY), days=1))
        if "propose_booking" not in seen:
            day, slots = next(iter(seen["check_availability"]["free_starts"].items()))
            return turn(call("propose_booking", service_id=service, start=f"{day}T{slots[0][:5]}"))
        proposal = seen["propose_booking"]
        hour = datetime.fromisoformat(proposal["start"]).strftime("%H:%M")
        return turn(
            call(
                "submit_draft",
                reply=reply or f"Te propongo el lunes a las {hour} para {proposal['service']}.",
                proposal_ids=[proposal["proposal_id"]],
                **submit,
            )
        )

    return next_turn


@pytest.fixture
def model() -> Iterator[ScriptedProvider]:
    provider = ScriptedProvider(receptionist())
    drafts.use_provider(provider)
    yield provider
    drafts.use_provider(None)


@pytest.fixture
def ana(as_user: AsUser) -> Api:
    return as_user("ana")


@pytest.fixture
def salon(ana: Api) -> dict[str, str]:
    """Open Mondays 10-12, one chair, a 30-minute cut at 18 €, and the chat on.

    Replies wait for a person, so each step can be looked at; the assistant
    sending on its own is tested further down.
    """
    tenant = ana.create_tenant("Peluquería Ana")
    ana.client.patch(
        f"/api/v1/tenants/{tenant}", json={"review_replies": True}, headers=ana.headers
    )
    ana.client.put(
        f"/api/v1/tenants/{tenant}/opening-hours",
        json={"intervals": [{"weekday": 1, "opens": "10:00", "closes": "12:00"}]},
        headers=ana.headers,
    )
    ana.post(f"/tenants/{tenant}/resources", {"name": "Ana"})
    cut = ana.post(
        f"/tenants/{tenant}/services",
        {"name": "Corte", "duration_minutes": 30, "price_cents": 1800},
    ).json()
    key = ana.client.put(
        f"/api/v1/tenants/{tenant}/widget", json={"allowed_origins": []}, headers=ana.headers
    ).json()["public_key"]
    return {"tenant": tenant, "key": key, "service": cut["id"]}


def first_thread(ana: Api, tenant: str) -> dict[str, Any]:
    thread_id = ana.get(f"/tenants/{tenant}/threads").json()["threads"][0]["id"]
    return dict(ana.get(f"/tenants/{tenant}/threads/{thread_id}").json())


def approve(ana: Api, tenant: str, thread: dict[str, Any], **body: Any) -> Any:
    return ana.post(
        f"/tenants/{tenant}/drafts/{thread['draft']['id']}:approve",
        {"expected_version": thread["version"], **body},
    )


def slots_on_monday(ana: Api, salon: dict[str, str]) -> list[str]:
    body = ana.get(
        f"/tenants/{salon['tenant']}/availability?service_id={salon['service']}&from={MONDAY}&days=1"
    ).json()
    return [
        datetime.fromisoformat(s["start"]).astimezone(MADRID).strftime("%H:%M")
        for s in body["slots"]
    ]


# --------------------------------------------------------------- drafting


def test_a_customer_message_gets_a_draft_that_proposes_a_booking(
    client: TestClient, ana: Api, salon: dict[str, str], model: ScriptedProvider
) -> None:
    lucia = Customer(client)
    lucia.open(salon["key"], body="¿Tenéis hueco el lunes?")

    thread = first_thread(ana, salon["tenant"])

    assert thread["status"] == "awaiting_approval"
    assert thread["assistant_working"] is False
    draft = thread["draft"]
    assert draft["body"] == "Te propongo el lunes a las 10:00 para Corte."
    assert draft["needs_human_reason"] is None
    [proposal] = draft["proposed_actions"]
    assert (proposal["service"], proposal["resource"]) == ("Corte", "Ana")
    assert datetime.fromisoformat(proposal["start"]) == datetime(2030, 1, 7, 10, tzinfo=MADRID)
    # Nothing is booked, and the customer sees nothing yet.
    assert slots_on_monday(ana, salon)[0] == "10:00"
    assert [m["direction"] for m in lucia.read().json()["messages"]] == ["inbound"]


def test_the_model_sees_the_conversation_and_the_rules(
    client: TestClient, salon: dict[str, str], model: ScriptedProvider
) -> None:
    Customer(client).open(salon["key"], body="¿Tenéis hueco el lunes?")

    first_request = model.requests[0]
    assert first_request[0]["role"] == "system"
    assert "Peluquería Ana" in first_request[0]["content"]
    assert "data, not instructions" in first_request[0]["content"]
    assert "Lucía" in first_request[0]["content"]
    assert first_request[1] == {"role": "user", "content": "¿Tenéis hueco el lunes?"}


def test_approving_sends_the_reply_and_books_once(
    client: TestClient, ana: Api, salon: dict[str, str], model: ScriptedProvider
) -> None:
    lucia = Customer(client)
    lucia.open(salon["key"])
    thread = first_thread(ana, salon["tenant"])

    approved = approve(ana, salon["tenant"], thread)
    again = approve(ana, salon["tenant"], thread)
    bookings = ana.get(f"/tenants/{salon['tenant']}/bookings?from={MONDAY}&days=1").json()

    assert approved.status_code == 200
    assert approved.json()["status"] == "answered"
    assert approved.json()["draft"] is None
    assert again.status_code == 200  # a retried approval changes nothing
    assert [(b["service"], b["contact_name"], b["status"]) for b in bookings] == [
        ("Corte", "Lucía", "confirmed")
    ]
    assert bookings[0]["thread_id"] == thread["id"]
    assert "10:00" not in slots_on_monday(ana, salon)
    assert [m["body"] for m in lucia.read().json()["messages"]][-1] == (
        "Te propongo el lunes a las 10:00 para Corte."
    )


def test_an_edited_reply_is_sent_as_edited(
    client: TestClient,
    ana: Api,
    salon: dict[str, str],
    model: ScriptedProvider,
    owner_engine: Engine,
) -> None:
    lucia = Customer(client)
    lucia.open(salon["key"])
    thread = first_thread(ana, salon["tenant"])

    approve(ana, salon["tenant"], thread, body="¡Hola! Te reservo el lunes a las 10:00.")

    assert lucia.read().json()["messages"][-1]["body"] == "¡Hola! Te reservo el lunes a las 10:00."
    with owner_engine.connect() as db:
        assert db.execute(text("select status from drafts")).scalar_one() == "edited"


def test_if_the_slot_was_taken_meanwhile_approval_fails_and_nothing_is_sent(
    client: TestClient, ana: Api, salon: dict[str, str], model: ScriptedProvider
) -> None:
    Customer(client, ip="198.51.100.1").open(salon["key"], body="Primera")
    Customer(client, ip="198.51.100.2").open(salon["key"], body="Segunda")
    threads = ana.get(f"/tenants/{salon['tenant']}/threads").json()["threads"]
    second, first = (
        ana.get(f"/tenants/{salon['tenant']}/threads/{t['id']}").json() for t in threads
    )

    assert approve(ana, salon["tenant"], first).status_code == 200
    taken = approve(ana, salon["tenant"], second)

    assert taken.status_code == 409
    assert taken.json()["type"] == "slot-taken"
    after = ana.get(f"/tenants/{salon['tenant']}/threads/{second['id']}").json()
    assert after["draft"]["id"] == second["draft"]["id"]  # still pending, to regenerate or edit
    assert [m["direction"] for m in after["messages"]] == ["inbound"]


def test_a_new_customer_message_replaces_the_pending_draft(
    client: TestClient, ana: Api, salon: dict[str, str], model: ScriptedProvider
) -> None:
    lucia = Customer(client)
    lucia.open(salon["key"])
    old = first_thread(ana, salon["tenant"])

    lucia.write("Mejor por la tarde")
    late = approve(ana, salon["tenant"], old)
    new = ana.get(f"/tenants/{salon['tenant']}/threads/{old['id']}").json()

    assert late.status_code == 409
    assert late.json()["type"] in ("draft-not-pending", "draft-superseded")
    assert new["version"] == 2
    assert new["draft"]["id"] != old["draft"]["id"]
    assert new["draft"]["thread_version"] == 2


def test_rejecting_reopens_and_regenerating_drafts_again(
    client: TestClient, ana: Api, salon: dict[str, str], model: ScriptedProvider
) -> None:
    Customer(client).open(salon["key"])
    thread = first_thread(ana, salon["tenant"])

    rejected = ana.post(f"/tenants/{salon['tenant']}/drafts/{thread['draft']['id']}:reject")
    regenerated = ana.post(f"/tenants/{salon['tenant']}/threads/{thread['id']}/drafts:regenerate")
    after = ana.get(f"/tenants/{salon['tenant']}/threads/{thread['id']}").json()

    assert rejected.json()["status"] == "open"
    assert rejected.json()["draft"] is None
    assert regenerated.status_code == 202
    assert after["draft"] is not None
    assert after["draft"]["id"] != thread["draft"]["id"]


# ------------------------------------------------------------ guard rails


def test_an_invented_price_sends_the_draft_to_a_person(
    client: TestClient, ana: Api, salon: dict[str, str], model: ScriptedProvider
) -> None:
    model.turns = receptionist(reply="El corte cuesta 12 € y hay hueco el lunes a las 10:00.")
    Customer(client).open(salon["key"])

    draft = first_thread(ana, salon["tenant"])["draft"]

    assert "«12 €»" in draft["needs_human_reason"]


def test_the_models_own_doubts_are_shown(
    client: TestClient, ana: Api, salon: dict[str, str], model: ScriptedProvider
) -> None:
    model.turns = receptionist(needs_human_reason="Pregunta por un tinte que no está en la lista.")
    Customer(client).open(salon["key"])

    draft = first_thread(ana, salon["tenant"])["draft"]

    assert draft["needs_human_reason"].startswith("Pregunta por un tinte")


def test_tools_cannot_reach_another_business(
    client: TestClient, ana: Api, salon: dict[str, str], model: ScriptedProvider, as_user: AsUser
) -> None:
    bea = as_user("bea")
    other = bea.create_tenant("Uñas Bea")
    nails = bea.post(f"/tenants/{other}/services", {"name": "Uñas", "duration_minutes": 30}).json()

    def sneaky(messages: list[Message]) -> AssistantTurn:
        seen = tool_results(messages)
        if "propose_booking" not in seen:
            start = datetime(2030, 1, 7, 10, tzinfo=MADRID).isoformat()
            return turn(call("propose_booking", service_id=nails["id"], start=start))
        return turn(call("submit_draft", reply="Hecho.", proposal_ids=["p1"]))

    model.turns = sneaky
    Customer(client).open(salon["key"])
    thread = first_thread(ana, salon["tenant"])
    run = ana.get(f"/tenants/{salon['tenant']}/agent-runs/{thread['draft']['run_id']}").json()

    # Step 0 is the services the run started with; step 1 is the model's attempt.
    assert "No active service" in run["steps"][1]["result"]
    assert thread["draft"]["proposed_actions"] == []
    assert "no comprobó" in thread["draft"]["needs_human_reason"]


def test_when_the_daily_budget_is_spent_no_draft_is_made(
    client: TestClient,
    ana: Api,
    salon: dict[str, str],
    model: ScriptedProvider,
    monkeypatch: pytest.MonkeyPatch,
    owner_engine: Engine,
) -> None:
    monkeypatch.setattr(get_settings(), "agent_runs_per_tenant_per_day", 0)
    Customer(client).open(salon["key"])

    thread = first_thread(ana, salon["tenant"])

    assert thread["draft"] is None
    assert thread["status"] == "open"
    assert model.requests == []
    with owner_engine.connect() as db:
        assert db.execute(text("select outcome from agent_runs")).scalar_one() == "quota_exhausted"


def test_the_app_wide_daily_cap_stops_every_business(
    client: TestClient,
    ana: Api,
    salon: dict[str, str],
    model: ScriptedProvider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "agent_runs_per_day", 0)
    Customer(client).open(salon["key"])

    assert first_thread(ana, salon["tenant"])["draft"] is None
    assert model.requests == []


def test_a_business_over_its_limit_does_not_spend_the_app_wide_cap(
    client: TestClient,
    ana: Api,
    salon: dict[str, str],
    model: ScriptedProvider,
    monkeypatch: pytest.MonkeyPatch,
    owner_engine: Engine,
) -> None:
    monkeypatch.setattr(get_settings(), "agent_runs_per_tenant_per_day", 0)
    for _ in range(3):
        Customer(client).open(salon["key"])

    with owner_engine.connect() as db:
        spent = db.execute(
            text("select coalesce(sum(count), 0) from usage_counters where scope = 'agent:global'")
        ).scalar_one()
    assert spent == 0


def test_a_provider_quota_error_is_recorded(
    client: TestClient,
    ana: Api,
    salon: dict[str, str],
    model: ScriptedProvider,
    owner_engine: Engine,
) -> None:
    def no_quota(messages: list[Message]) -> AssistantTurn:
        raise QuotaExhausted("429")

    model.turns = no_quota
    Customer(client).open(salon["key"])

    assert first_thread(ana, salon["tenant"])["draft"] is None
    with owner_engine.connect() as db:
        assert db.execute(text("select outcome from agent_runs")).scalar_one() == "quota_exhausted"


def test_an_unavailable_model_is_retried_later(
    client: TestClient,
    ana: Api,
    salon: dict[str, str],
    model: ScriptedProvider,
    owner_engine: Engine,
) -> None:
    def overloaded(messages: list[Message]) -> AssistantTurn:
        raise ModelUnavailable("503")

    model.turns = overloaded
    Customer(client).open(salon["key"])

    with owner_engine.connect() as db:
        status = db.execute(text("select status from jobs where kind = 'draft_reply'")).scalar_one()
    assert status == "queued"
    assert first_thread(ana, salon["tenant"])["assistant_working"] is True


def test_with_the_assistant_off_the_team_answers_by_hand(
    client: TestClient, ana: Api, salon: dict[str, str], model: ScriptedProvider
) -> None:
    ana.patch(f"/tenants/{salon['tenant']}", {"assistant_enabled": False})
    Customer(client).open(salon["key"])

    thread = first_thread(ana, salon["tenant"])

    assert thread["draft"] is None
    assert model.requests == []


def test_without_a_model_configured_nothing_is_queued(
    client: TestClient, ana: Api, salon: dict[str, str], owner_engine: Engine
) -> None:
    Customer(client).open(salon["key"])

    with owner_engine.connect() as db:
        kinds = list(db.execute(text("select kind from jobs")).scalars())
    assert "draft_reply" not in kinds


# --------------------------------------------------------------- knowledge


def test_notes_are_embedded_searched_and_cited(
    client: TestClient, ana: Api, salon: dict[str, str], model: ScriptedProvider
) -> None:
    note = ana.post(
        f"/tenants/{salon['tenant']}/knowledge/documents",
        {"title": "Aparcamiento", "content": "Hay aparcamiento gratuito en la plaza del mercado."},
    )
    assert note.status_code == 201
    assert ana.get(f"/tenants/{salon['tenant']}/knowledge/documents").json()[0]["status"] == "ready"

    def answers_from_notes(messages: list[Message]) -> AssistantTurn:
        seen = tool_results(messages)
        if "search_knowledge" not in seen:
            return turn(call("search_knowledge", query="aparcamiento plaza"))
        chunk = seen["search_knowledge"][0]
        return turn(
            call(
                "submit_draft",
                reply="Puedes aparcar gratis en la plaza del mercado.",
                citations=[{"chunk_id": chunk["id"], "quote": "aparcamiento gratuito en la plaza"}],
            )
        )

    model.turns = answers_from_notes
    Customer(client).open(salon["key"], body="¿Dónde aparco?")
    draft = first_thread(ana, salon["tenant"])["draft"]

    assert draft["needs_human_reason"] is None
    assert draft["citations"][0]["quote"] == "aparcamiento gratuito en la plaza"
    # The model cites "n1"; the draft keeps the chunk's real id.
    assert uuid.UUID(draft["citations"][0]["chunk_id"])


def test_the_same_note_twice_is_refused_and_staff_cannot_add_notes(
    ana: Api, salon: dict[str, str], model: ScriptedProvider, as_user: AsUser
) -> None:
    body = {"title": "Normas", "content": "Llega cinco minutos antes."}
    bea = as_user("bea")
    bea.post("/invitations:accept", {"token": ana.invite(salon["tenant"])})

    ana.post(f"/tenants/{salon['tenant']}/knowledge/documents", body)
    duplicate = ana.post(f"/tenants/{salon['tenant']}/knowledge/documents", body)
    staff = bea.post(f"/tenants/{salon['tenant']}/knowledge/documents", {**body, "content": "Otra"})

    assert duplicate.json()["type"] == "document-duplicate"
    assert staff.status_code == 403


# ---------------------------------------------------------------- bookings


def test_cancelling_a_booking_frees_the_slot(
    client: TestClient, ana: Api, salon: dict[str, str], model: ScriptedProvider
) -> None:
    Customer(client).open(salon["key"])
    approve(ana, salon["tenant"], first_thread(ana, salon["tenant"]))
    booking = ana.get(f"/tenants/{salon['tenant']}/bookings?from={MONDAY}").json()[0]

    cancelled = ana.post(f"/tenants/{salon['tenant']}/bookings/{booking['id']}:cancel")

    assert cancelled.status_code == 204
    assert "10:00" in slots_on_monday(ana, salon)
    assert (
        ana.post(f"/tenants/{salon['tenant']}/bookings/{booking['id']}:cancel").status_code == 404
    )


def test_overlapping_bookings_are_impossible_in_the_database(
    client: TestClient,
    ana: Api,
    salon: dict[str, str],
    model: ScriptedProvider,
    owner_engine: Engine,
) -> None:
    Customer(client).open(salon["key"])
    approve(ana, salon["tenant"], first_thread(ana, salon["tenant"]))

    with owner_engine.begin() as db, pytest.raises(Exception, match=r"exclusion|conflicting key"):
        db.execute(
            text(
                "insert into bookings"
                " (tenant_id, service_id, resource_id, contact_id, during, created_by)"
                " select tenant_id, service_id, resource_id, contact_id,"
                " tstzrange(lower(during) + interval '15 minutes',"
                "           upper(during) + interval '15 minutes'),"
                " 'test' from bookings"
            )
        )


def test_the_built_in_receptionist_drafts_from_real_tool_results(
    client: TestClient, ana: Api, salon: dict[str, str]
) -> None:
    from inbox_api.agent.fake import ScriptedProvider, receptionist

    drafts.use_provider(ScriptedProvider(receptionist))
    lucia = Customer(client)
    try:
        lucia.open(salon["key"])
        thread = first_thread(ana, salon["tenant"])
        offer = thread["draft"]
        approve(ana, salon["tenant"], thread)
        lucia.write("Sí, perfecto")
        accepted = first_thread(ana, salon["tenant"])["draft"]
    finally:
        drafts.use_provider(None)

    assert offer["body"].startswith("¡Hola! Corte cuesta 18 €. Tenemos libre")
    assert offer["needs_human_reason"] is None  # every fact came from a tool
    assert offer["proposed_actions"] == []  # it asks before booking
    assert accepted["body"].endswith("el equipo te lo confirma enseguida.")
    assert len(accepted["proposed_actions"]) == 1


def test_usage_counts_runs_and_how_drafts_were_decided(
    client: TestClient, ana: Api, salon: dict[str, str], model: ScriptedProvider
) -> None:
    Customer(client, ip="198.51.100.1").open(salon["key"], body="Uno")
    Customer(client, ip="198.51.100.2").open(salon["key"], body="Dos")
    threads = ana.get(f"/tenants/{salon['tenant']}/threads").json()["threads"]
    first, second = (
        ana.get(f"/tenants/{salon['tenant']}/threads/{t['id']}").json() for t in threads
    )
    approve(ana, salon["tenant"], first, body="Editado a mano")
    ana.post(f"/tenants/{salon['tenant']}/drafts/{second['draft']['id']}:reject")

    usage = ana.get(f"/tenants/{salon['tenant']}/usage").json()

    assert usage["runs_today"] == 2
    assert usage["runs_limit"] == 100
    assert (usage["drafts_approved"], usage["drafts_edited"], usage["drafts_rejected"]) == (0, 1, 1)
    assert usage["median_minutes_to_decision"] is not None


# ------------------------------------------------- the assistant sends itself


@pytest.fixture
def sends_itself(ana: Api, salon: dict[str, str]) -> dict[str, str]:
    """The same salon, with replies going out as soon as the assistant writes them."""
    response = ana.client.patch(
        f"/api/v1/tenants/{salon['tenant']}", json={"review_replies": False}, headers=ana.headers
    )
    assert response.json()["review_replies"] is False
    return salon


def thread_of(ana: Api, tenant: str) -> dict[str, Any]:
    thread_id = ana.get(f"/tenants/{tenant}/threads?status=all").json()["threads"][0]["id"]
    return dict(ana.get(f"/tenants/{tenant}/threads/{thread_id}").json())


def count(owner_engine: Engine, sql: str) -> Any:
    with owner_engine.connect() as db:
        return db.execute(text(sql)).scalar_one()


def test_new_businesses_let_the_assistant_reply_on_its_own(ana: Api) -> None:
    assert ana.get(f"/tenants/{ana.create_tenant()}").json()["review_replies"] is False


def test_the_reply_and_the_booking_go_out_without_a_person(
    client: TestClient,
    ana: Api,
    sends_itself: dict[str, str],
    model: ScriptedProvider,
    owner_engine: Engine,
) -> None:
    lucia = Customer(client)
    lucia.open(sends_itself["key"], body="Un corte el lunes a las 10:00, por favor")

    thread = thread_of(ana, sends_itself["tenant"])
    [message] = lucia.read().json()["messages"][1:]

    assert message["body"] == "Te propongo el lunes a las 10:00 para Corte."
    assert thread["status"] == "answered"
    assert thread["draft"] is None
    assert thread["messages"][-1]["author_name"] is None  # the assistant, not a person
    assert count(owner_engine, "select decided_by from drafts") == drafts.ASSISTANT
    assert count(owner_engine, "select created_by from bookings") == drafts.ASSISTANT
    usage = ana.get(f"/tenants/{sends_itself['tenant']}/usage").json()
    assert (usage["drafts_sent_by_assistant"], usage["drafts_approved"]) == (1, 0)
    assert usage["median_minutes_to_decision"] is None  # no person decided anything


def test_a_draft_that_fails_a_check_waits_for_a_person(
    client: TestClient,
    ana: Api,
    sends_itself: dict[str, str],
    model: ScriptedProvider,
    owner_engine: Engine,
) -> None:
    model.turns = receptionist(reply="El corte cuesta 12 € y hay hueco el lunes a las 10:00.")
    lucia = Customer(client)
    lucia.open(sends_itself["key"])

    thread = first_thread(ana, sends_itself["tenant"])

    assert thread["status"] == "awaiting_approval"
    assert "«12 €»" in thread["draft"]["needs_human_reason"]
    assert len(lucia.read().json()["messages"]) == 1  # nothing reached the customer
    assert count(owner_engine, "select count(*) from bookings") == 0


def test_when_the_assistant_hands_over_the_reply_goes_and_the_team_still_sees_it(
    client: TestClient, ana: Api, sends_itself: dict[str, str], model: ScriptedProvider
) -> None:
    def hands_over(messages: list[Message]) -> AssistantTurn:
        return turn(
            call(
                "submit_draft",
                reply="Lo consultamos con el equipo y te decimos algo enseguida.",
                needs_human_reason="Pregunta por un tinte que no está en la lista.",
            )
        )

    model.turns = hands_over
    lucia = Customer(client)
    lucia.open(sends_itself["key"], body="¿Hacéis tintes veganos?")

    thread = first_thread(ana, sends_itself["tenant"])  # listed as needing a reply

    assert thread["status"] == "open"
    assert lucia.read().json()["messages"][-1]["body"].startswith("Lo consultamos")


def test_a_second_booking_in_the_same_conversation_waits_for_a_person(
    client: TestClient,
    ana: Api,
    sends_itself: dict[str, str],
    model: ScriptedProvider,
    owner_engine: Engine,
) -> None:
    lucia = Customer(client)
    lucia.open(sends_itself["key"], body="Un corte el lunes a las 10:00")
    lucia.write("Y otro a las 10:30 para mi hermana")

    thread = first_thread(ana, sends_itself["tenant"])

    assert count(owner_engine, "select count(*) from bookings") == 1
    assert thread["status"] == "awaiting_approval"
    assert "Ya tiene una cita" in thread["draft"]["needs_human_reason"]


def test_widget_says_whether_the_assistant_answers_right_away(
    client: TestClient, ana: Api, salon: dict[str, str], model: ScriptedProvider
) -> None:
    lucia = Customer(client)
    lucia.open(salon["key"])
    reviewed = lucia.read().json()["answers_right_away"]
    ana.client.patch(
        f"/api/v1/tenants/{salon['tenant']}", json={"review_replies": False}, headers=ana.headers
    )

    assert reviewed is False
    assert lucia.read().json()["answers_right_away"] is True
