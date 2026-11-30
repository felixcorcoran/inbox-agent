"""Stripe over plain HTTP: checkout, the customer portal, and webhook signatures.

No SDK, as with the model (decisión 0016): a handful of form-encoded calls,
all visible here. Meant for test mode (sk_test_ keys).
"""

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Any

import httpx

PRO_LOOKUP_KEY = "inbox_agent_pro_monthly"
PRO_PRICE_CENTS = 1900
SIGNATURE_TOLERANCE_SECONDS = 300


class StripeError(Exception):
    """Stripe refused or could not be reached."""


@dataclass(frozen=True)
class StripeClient:
    secret_key: str
    base_url: str = "https://api.stripe.com/v1"
    transport: httpx.BaseTransport | None = None  # tests pass a mock

    def _client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {self.secret_key}"},
            timeout=15,
            transport=self.transport,
        )

    def _call(
        self,
        method: str,
        path: str,
        data: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else {}
        try:
            with self._client() as client:
                response = client.request(
                    method,
                    path,
                    data=data if method == "POST" else None,
                    params=data if method == "GET" else None,
                    headers=headers,
                )
        except httpx.HTTPError as exc:
            raise StripeError(type(exc).__name__) from exc
        if response.status_code >= 400:
            message = (
                response.json().get("error", {}).get("message", "") if response.content else ""
            )
            raise StripeError(f"Stripe answered {response.status_code}: {message[:200]}")
        result: dict[str, Any] = response.json()
        return result

    def pro_price_id(self) -> str:
        """The Pro monthly price, created the first time it is needed."""
        found = self._call(
            "GET", "/prices", {"lookup_keys[]": PRO_LOOKUP_KEY, "active": "true", "limit": "1"}
        )
        if found.get("data"):
            return str(found["data"][0]["id"])
        product = self._call(
            "POST",
            "/products",
            {"name": "inbox-agent Pro", "description": "500 respuestas del asistente al día"},
            idempotency_key="inbox-agent-pro-product",
        )
        price = self._call(
            "POST",
            "/prices",
            {
                "product": product["id"],
                "currency": "eur",
                "unit_amount": str(PRO_PRICE_CENTS),
                "recurring[interval]": "month",
                "lookup_key": PRO_LOOKUP_KEY,
            },
            idempotency_key="inbox-agent-pro-price",
        )
        return str(price["id"])

    def create_customer(self, *, tenant_id: str, name: str, email: str) -> str:
        customer = self._call(
            "POST",
            "/customers",
            {"name": name, "email": email, "metadata[tenant_id]": tenant_id},
            idempotency_key=f"customer-{tenant_id}",
        )
        return str(customer["id"])

    def checkout_url(
        self, *, customer_id: str, tenant_id: str, success_url: str, cancel_url: str
    ) -> str:
        session = self._call(
            "POST",
            "/checkout/sessions",
            {
                "mode": "subscription",
                "customer": customer_id,
                "client_reference_id": tenant_id,
                "line_items[0][price]": self.pro_price_id(),
                "line_items[0][quantity]": "1",
                "subscription_data[metadata][tenant_id]": tenant_id,
                "success_url": success_url,
                "cancel_url": cancel_url,
                "locale": "es",
            },
        )
        return str(session["url"])

    def portal_url(self, *, customer_id: str, return_url: str) -> str:
        session = self._call(
            "POST", "/billing_portal/sessions", {"customer": customer_id, "return_url": return_url}
        )
        return str(session["url"])


class InvalidSignature(Exception):
    pass


def verify_event(
    payload: bytes, signature_header: str, secret: str, *, now: float | None = None
) -> dict[str, Any]:
    """The event, if Stripe signed it recently; otherwise InvalidSignature.

    Stripe signs "{timestamp}.{body}" with HMAC-SHA256 and sends
    "t=<timestamp>,v1=<signature>[,v1=...]". Old timestamps are refused so a
    captured request cannot be replayed later.
    """
    parts: dict[str, list[str]] = {}
    for item in signature_header.split(","):
        key, _, value = item.strip().partition("=")
        parts.setdefault(key, []).append(value)
    try:
        timestamp = int(parts["t"][0])
    except (KeyError, ValueError) as exc:
        raise InvalidSignature("no timestamp") from exc
    if abs((now or time.time()) - timestamp) > SIGNATURE_TOLERANCE_SECONDS:
        raise InvalidSignature("timestamp outside the tolerance")
    expected = hmac.new(
        secret.encode(), f"{timestamp}.".encode() + payload, hashlib.sha256
    ).hexdigest()
    if not any(hmac.compare_digest(expected, given) for given in parts.get("v1", [])):
        raise InvalidSignature("signature mismatch")
    event: dict[str, Any] = json.loads(payload)
    return event


def sign(payload: bytes, secret: str, timestamp: int) -> str:
    """A Stripe-Signature header, as Stripe would send it. For tests and local tools."""
    signature = hmac.new(
        secret.encode(), f"{timestamp}.".encode() + payload, hashlib.sha256
    ).hexdigest()
    return f"t={timestamp},v1={signature}"
