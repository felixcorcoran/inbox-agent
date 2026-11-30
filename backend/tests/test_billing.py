"""Plans with Stripe in test mode, against a fake Stripe that answers like the real one."""

import json
import time
from collections.abc import Callable, Iterator
from typing import Any
from urllib.parse import parse_qs

import httpx
import pytest
from fastapi.testclient import TestClient

from inbox_api.adapters.stripe import (
    PRO_LOOKUP_KEY,
    InvalidSignature,
    StripeClient,
    sign,
    verify_event,
)
from inbox_api.http import billing
from inbox_api.settings import get_settings
from tests.conftest import Api, MakeToken

AsUser = Callable[[str], Api]
SECRET = "whsec_test_secret"


class FakeStripe:
    """Just enough of Stripe's API: prices by lookup key, customers, sessions."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict[str, list[str]]]] = []
        self.prices: dict[str, str] = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        form = parse_qs(request.content.decode()) if request.content else {}
        query = parse_qs(request.url.query.decode())
        self.calls.append((request.method, request.url.path, form or query))
        path = request.url.path.removeprefix("/v1")
        if path == "/prices" and request.method == "GET":
            key = query.get("lookup_keys[]", [""])[0]
            found = [{"id": self.prices[key]}] if key in self.prices else []
            return httpx.Response(200, json={"data": found})
        if path == "/products":
            return httpx.Response(200, json={"id": "prod_1"})
        if path == "/prices":
            self.prices[form["lookup_key"][0]] = "price_pro"
            return httpx.Response(200, json={"id": "price_pro"})
        if path == "/customers":
            return httpx.Response(200, json={"id": "cus_1"})
        if path == "/checkout/sessions":
            return httpx.Response(200, json={"url": "https://checkout.stripe.test/s/1"})
        if path == "/billing_portal/sessions":
            return httpx.Response(200, json={"url": "https://billing.stripe.test/p/1"})
        return httpx.Response(404, json={"error": {"message": "unknown"}})

    def paths(self) -> list[str]:
        return [f"{m} {p.removeprefix('/v1')}" for m, p, _ in self.calls]


@pytest.fixture
def fake_stripe(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeStripe]:
    fake = FakeStripe()
    billing.use_stripe(StripeClient(secret_key="sk_test_x", transport=httpx.MockTransport(fake)))
    monkeypatch.setattr(get_settings(), "stripe_webhook_secret", SECRET)
    yield fake
    billing.use_stripe(None)


@pytest.fixture
def ana(as_user: AsUser) -> Api:
    return as_user("ana")


@pytest.fixture
def salon(ana: Api) -> str:
    return ana.create_tenant("Peluquería Ana")


def deliver(client: TestClient, event: dict[str, Any], *, at: int | None = None) -> Any:
    payload = json.dumps(event).encode()
    return client.post(
        "/api/v1/stripe/webhook",
        content=payload,
        headers={"Stripe-Signature": sign(payload, SECRET, at or int(time.time()))},
    )


def subscription_event(
    event_id: str, kind: str, tenant: str, status: str = "active"
) -> dict[str, Any]:
    return {
        "id": event_id,
        "type": f"customer.subscription.{kind}",
        "data": {
            "object": {
                "id": "sub_1",
                "customer": "cus_1",
                "status": status,
                "metadata": {"tenant_id": tenant},
                "items": {"data": [{"current_period_end": 1_900_000_000}]},
            }
        },
    }


# ------------------------------------------------------------ checkout


def test_checkout_creates_the_customer_and_price_once(
    ana: Api, salon: str, fake_stripe: FakeStripe
) -> None:
    first = ana.post(f"/tenants/{salon}/billing:checkout")
    second = ana.post(f"/tenants/{salon}/billing:checkout")

    assert first.json() == {"url": "https://checkout.stripe.test/s/1"}
    assert second.status_code == 200
    assert fake_stripe.paths().count("POST /customers") == 1
    assert fake_stripe.paths().count("POST /prices") == 1
    session = next(f for m, p, f in fake_stripe.calls if p.endswith("/checkout/sessions"))
    assert session["client_reference_id"] == [salon]
    assert session["subscription_data[metadata][tenant_id]"] == [salon]
    assert session["mode"] == ["subscription"]
    price = next(f for m, p, f in fake_stripe.calls if m == "POST" and p.endswith("/prices"))
    assert price["lookup_key"] == [PRO_LOOKUP_KEY]
    assert price["unit_amount"] == ["1900"]


def test_only_owners_of_real_businesses_can_pay(
    ana: Api, salon: str, fake_stripe: FakeStripe, as_user: AsUser
) -> None:
    bea = as_user("bea")
    bea.post("/invitations:accept", {"token": ana.invite(salon)})

    assert bea.post(f"/tenants/{salon}/billing:checkout").status_code == 403
    assert bea.get(f"/tenants/{salon}/billing").json()["plan"] == "free"


def test_demos_cannot_pay(
    client: TestClient, make_token: MakeToken, fake_stripe: FakeStripe
) -> None:
    guest = Api(client, make_token("guest", is_anonymous=True))
    tenant = client.post("/api/v1/demo/sandboxes", headers=guest.headers).json()["tenant_id"]

    assert guest.get(f"/tenants/{tenant}/billing").json()["available"] is False
    assert guest.post(f"/tenants/{tenant}/billing:checkout").json()["type"] == "billing-unavailable"


def test_without_stripe_configured_plans_are_not_offered(ana: Api, salon: str) -> None:
    assert ana.get(f"/tenants/{salon}/billing").json()["available"] is False
    assert ana.post(f"/tenants/{salon}/billing:checkout").status_code == 409


def test_the_portal_needs_a_customer(ana: Api, salon: str, fake_stripe: FakeStripe) -> None:
    before = ana.post(f"/tenants/{salon}/billing:portal")
    ana.post(f"/tenants/{salon}/billing:checkout")
    after = ana.post(f"/tenants/{salon}/billing:portal")

    assert before.json()["type"] == "no-subscription"
    assert after.json() == {"url": "https://billing.stripe.test/p/1"}


# ------------------------------------------------------------- webhook


def test_a_subscription_turns_pro_and_raises_the_assistant_limit(
    client: TestClient, ana: Api, salon: str, fake_stripe: FakeStripe
) -> None:
    ana.post(f"/tenants/{salon}/billing:checkout")

    delivered = deliver(client, subscription_event("evt_1", "created", salon))
    plan = ana.get(f"/tenants/{salon}/billing").json()

    assert delivered.json() == {"received": True, "duplicate": False}
    assert (plan["plan"], plan["status"]) == ("pro", "active")
    assert plan["current_period_end"].startswith("2030-03-17")
    assert ana.get(f"/tenants/{salon}/usage").json()["runs_limit"] == 500


def test_cancelling_goes_back_to_free(
    client: TestClient, ana: Api, salon: str, fake_stripe: FakeStripe
) -> None:
    deliver(client, subscription_event("evt_1", "created", salon))
    deliver(client, subscription_event("evt_2", "deleted", salon, status="canceled"))

    plan = ana.get(f"/tenants/{salon}/billing").json()

    assert (plan["plan"], plan["status"]) == ("free", "canceled")
    assert ana.get(f"/tenants/{salon}/usage").json()["runs_limit"] == 100


def test_an_unpaid_subscription_is_not_pro(
    client: TestClient, ana: Api, salon: str, fake_stripe: FakeStripe
) -> None:
    deliver(client, subscription_event("evt_1", "updated", salon, status="unpaid"))

    assert ana.get(f"/tenants/{salon}/billing").json()["plan"] == "free"


def test_a_resent_event_changes_nothing(
    client: TestClient, ana: Api, salon: str, fake_stripe: FakeStripe
) -> None:
    deliver(client, subscription_event("evt_1", "created", salon))
    deliver(client, subscription_event("evt_2", "deleted", salon, status="canceled"))

    again = deliver(client, subscription_event("evt_1", "created", salon))

    assert again.json()["duplicate"] is True
    assert ana.get(f"/tenants/{salon}/billing").json()["plan"] == "free"


def test_checkout_completed_also_finds_the_business_by_reference(
    client: TestClient, ana: Api, salon: str, fake_stripe: FakeStripe
) -> None:
    event = {
        "id": "evt_9",
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "mode": "subscription",
                "client_reference_id": salon,
                "customer": "cus_1",
                "subscription": "sub_1",
            }
        },
    }

    deliver(client, event)

    assert ana.get(f"/tenants/{salon}/billing").json()["plan"] == "pro"


def test_forged_or_old_webhooks_are_refused(
    client: TestClient, ana: Api, salon: str, fake_stripe: FakeStripe
) -> None:
    payload = json.dumps(subscription_event("evt_1", "created", salon)).encode()

    forged = client.post(
        "/api/v1/stripe/webhook",
        content=payload,
        headers={"Stripe-Signature": sign(payload, "whsec_someone_else", int(time.time()))},
    )
    old = deliver(client, subscription_event("evt_2", "created", salon), at=int(time.time()) - 600)
    unsigned = client.post("/api/v1/stripe/webhook", content=payload)

    assert (forged.status_code, old.status_code, unsigned.status_code) == (400, 400, 400)
    assert ana.get(f"/tenants/{salon}/billing").json()["plan"] == "free"


def test_events_for_unknown_businesses_are_accepted_and_ignored(
    client: TestClient, fake_stripe: FakeStripe
) -> None:
    unknown = subscription_event("evt_1", "created", "00000000-0000-0000-0000-000000000000")

    assert deliver(client, unknown).status_code == 200


def test_signature_checking_matches_stripes_scheme() -> None:
    payload = b'{"id": "evt_1"}'
    header = sign(payload, SECRET, 1_700_000_000)

    assert verify_event(payload, header, SECRET, now=1_700_000_100) == {"id": "evt_1"}
    with pytest.raises(InvalidSignature):
        verify_event(payload + b" ", header, SECRET, now=1_700_000_100)
    with pytest.raises(InvalidSignature):
        verify_event(payload, header, SECRET, now=1_700_001_000)
