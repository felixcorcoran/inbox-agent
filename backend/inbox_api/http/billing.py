"""Plans and Stripe (test mode): checkout, the customer portal, and the webhook."""

import logging
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Header, Request
from pydantic import BaseModel
from sqlalchemy import Connection, text

from inbox_api.adapters.stripe import (
    PRO_PRICE_CENTS,
    InvalidSignature,
    StripeClient,
    StripeError,
    verify_event,
)
from inbox_api.db import app_transaction
from inbox_api.http.deps import CurrentMember, UserDb
from inbox_api.http.errors import ApiError
from inbox_api.settings import get_settings

router = APIRouter()
log = logging.getLogger(__name__)

_override: StripeClient | None = None


def use_stripe(client: StripeClient | None) -> None:
    """Tests swap Stripe here."""
    global _override
    _override = client


def stripe() -> StripeClient | None:
    if _override is not None:
        return _override
    key = get_settings().stripe_secret_key
    return StripeClient(secret_key=key) if key else None


class Billing(BaseModel):
    plan: Literal["free", "pro"]
    status: str
    current_period_end: datetime | None
    pro_price_cents: int
    available: bool  # false: Stripe is not configured, or this is a demo


class Redirect(BaseModel):
    url: str


def _row(db: Connection, tenant_id: Any) -> Any:
    return db.execute(
        text(
            "select s.plan, s.status, s.current_period_end, s.stripe_customer_id, t.is_demo,"
            " t.name from tenants t left join subscriptions s on s.tenant_id = t.id"
            " where t.id = :t"
        ),
        {"t": tenant_id},
    ).one()


@router.get("/tenants/{tenant_id}/billing")
def get_billing(member: CurrentMember, db: UserDb) -> Billing:
    row = _row(db, member.tenant_id)
    return Billing(
        plan=row.plan or "free",
        status=row.status or "none",
        current_period_end=row.current_period_end,
        pro_price_cents=PRO_PRICE_CENTS,
        available=stripe() is not None and not row.is_demo,
    )


def _ready(member: Any, db: Connection) -> tuple[StripeClient, Any]:
    member.require_owner()
    client = stripe()
    row = _row(db, member.tenant_id)
    if client is None or row.is_demo:
        raise ApiError(409, "billing-unavailable", "Plans are not available here")
    return client, row


@router.post("/tenants/{tenant_id}/billing:checkout")
def start_checkout(member: CurrentMember, db: UserDb) -> Redirect:
    """A Stripe Checkout page for the Pro plan. The plan changes when the webhook says so."""
    client, row = _ready(member, db)
    back = f"{get_settings().app_url}/app/{member.tenant_id}/ajustes"
    try:
        customer = row.stripe_customer_id or client.create_customer(
            tenant_id=str(member.tenant_id), name=row.name, email=member.user.email
        )
        if not row.stripe_customer_id:
            db.execute(
                text("select set_stripe_customer(:t, :c)"), {"t": member.tenant_id, "c": customer}
            )
        url = client.checkout_url(
            customer_id=customer,
            tenant_id=str(member.tenant_id),
            success_url=f"{back}?pago=hecho#plan",
            cancel_url=f"{back}#plan",
        )
    except StripeError as exc:
        log.warning("stripe checkout failed: %s", exc)
        raise ApiError(502, "billing-provider-error", "The payment provider failed") from exc
    return Redirect(url=url)


@router.post("/tenants/{tenant_id}/billing:portal")
def open_portal(member: CurrentMember, db: UserDb) -> Redirect:
    """Stripe's customer portal: change card, see invoices, cancel."""
    client, row = _ready(member, db)
    if not row.stripe_customer_id:
        raise ApiError(409, "no-subscription", "There is no subscription to manage")
    try:
        url = client.portal_url(
            customer_id=row.stripe_customer_id,
            return_url=f"{get_settings().app_url}/app/{member.tenant_id}/ajustes#plan",
        )
    except StripeError as exc:
        raise ApiError(502, "billing-provider-error", "The payment provider failed") from exc
    return Redirect(url=url)


# ---------------------------------------------------------------- webhook

ACTIVE = {"active", "trialing", "past_due"}


class Received(BaseModel):
    received: bool
    duplicate: bool = False


def _period_end(subscription: dict[str, Any]) -> datetime | None:
    # Newer API versions keep it on each item; older ones on the subscription.
    value = subscription.get("current_period_end")
    items = (subscription.get("items") or {}).get("data") or []
    if value is None and items:
        value = items[0].get("current_period_end")
    return datetime.fromtimestamp(value, UTC) if value else None


@router.post("/stripe/webhook")
async def stripe_webhook(
    request: Request, signature: Annotated[str | None, Header(alias="Stripe-Signature")] = None
) -> Received:
    secret = get_settings().stripe_webhook_secret
    if not secret:
        raise ApiError(404, "http-404", "Not Found")
    payload = await request.body()
    try:
        event = verify_event(payload, signature or "", secret)
    except InvalidSignature as exc:
        log.warning("rejected stripe webhook: %s", exc)
        raise ApiError(400, "invalid-signature", "Invalid signature") from exc

    obj = event.get("data", {}).get("object", {})
    with app_transaction() as db:
        # Stored first, in the same transaction as its effect: a resend is a no-op,
        # and a failure rolls both back so Stripe retries.
        if not db.execute(
            text("select record_stripe_event(:id, :type)"),
            {"id": event["id"], "type": event["type"]},
        ).scalar_one():
            return Received(received=True, duplicate=True)

        if event["type"].startswith("customer.subscription."):
            status = obj.get("status", "canceled")
            deleted = event["type"] == "customer.subscription.deleted"
            db.execute(
                text(
                    "select apply_subscription(cast(:t as uuid), :customer, :subscription,"
                    " :status, :plan, :period_end)"
                ),
                {
                    "t": (obj.get("metadata") or {}).get("tenant_id"),
                    "customer": obj.get("customer"),
                    "subscription": obj.get("id"),
                    "status": "canceled" if deleted else status,
                    "plan": "pro" if status in ACTIVE and not deleted else "free",
                    "period_end": _period_end(obj),
                },
            )
        elif event["type"] == "checkout.session.completed" and obj.get("mode") == "subscription":
            # The subscription events carry the details; this makes the plan show
            # at once even if they arrive later.
            db.execute(
                text(
                    "select apply_subscription(cast(:t as uuid), :customer, :subscription,"
                    " 'active', 'pro', null)"
                ),
                {
                    "t": obj.get("client_reference_id"),
                    "customer": obj.get("customer"),
                    "subscription": obj.get("subscription"),
                },
            )
    return Received(received=True)
