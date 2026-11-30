"""The public demo (decisión 0012): a sandbox business per visitor, copied from a template.

The template lives here, in code, so the demo, the end-to-end tests and the
agent's evals all use the same invented business. Nothing in it is real.
"""

import hashlib
import secrets
import uuid
from datetime import timedelta

from sqlalchemy import Connection, text

from inbox_api.auth import User
from inbox_api.jobs.queue import enqueue
from inbox_api.settings import get_settings

NAME = "Peluquería Demo"

SERVICES = [
    # name, minutes, price in cents (None: on request)
    ("Corte de pelo", 30, 1800),
    ("Corte y peinado", 45, 2800),
    ("Tinte", 90, 4500),
    ("Manicura", 40, 2000),
    ("Mechas", 120, None),
]

RESOURCES = ["Marta", "Javi"]

HOURS = [
    # ISO weekday, opens, closes: split days Monday to Friday, mornings on Saturday
    *[(day, "10:00", "14:00") for day in range(1, 6)],
    *[(day, "17:00", "20:00") for day in range(1, 6)],
    (6, "10:00", "14:00"),
]

NOTES = [
    (
        "Cómo llegar",
        "Estamos en la calle del Ejemplo 12, en el centro de Málaga, junto al mercado.\n\n"
        "Hay un aparcamiento público en la plaza del Mercado, a dos minutos andando. "
        "La parada de autobús más cercana es Mercado Central.",
    ),
    (
        "Normas y pagos",
        "Si no puedes venir, avísanos con al menos 24 horas de antelación para dar el hueco "
        "a otra persona.\n\n"
        "Se puede pagar con tarjeta, en efectivo o con Bizum.\n\n"
        "Para tintes y mechas hacemos una prueba de alergia 48 horas antes, gratis.",
    ),
]


class DemoUnavailable(Exception):
    pass


def create_sandbox(db: Connection, user: User) -> uuid.UUID:
    """The visitor's sandbox: a new one, or the one they already have."""
    settings = get_settings()
    tenant_id: uuid.UUID = db.execute(
        text(
            "select create_demo_tenant(:uid, :email, :display, :name, :slug,"
            " make_interval(hours => :hours), :max_live)"
        ),
        {
            "uid": user.id,
            "email": user.email,
            "display": user.name,
            "name": NAME,
            "slug": f"demo-{secrets.token_hex(6)}",
            "hours": settings.demo_lifetime_hours,
            "max_live": settings.demo_max_live,
        },
    ).scalar_one()
    db.execute(text("select set_config('app.tenant_id', :t, true)"), {"t": str(tenant_id)})
    already_filled = db.execute(
        text("select exists (select 1 from services where tenant_id = :t)"), {"t": tenant_id}
    ).scalar_one()
    if not already_filled:
        _fill(db, tenant_id)
    return tenant_id


def _fill(db: Connection, tenant_id: uuid.UUID) -> None:
    db.execute(
        text(
            "insert into services (tenant_id, name, duration_minutes, price_cents)"
            " values (:t, :name, :minutes, :price)"
        ),
        [{"t": tenant_id, "name": n, "minutes": m, "price": p} for n, m, p in SERVICES],
    )
    db.execute(
        text("insert into resources (tenant_id, name) values (:t, :name)"),
        [{"t": tenant_id, "name": name} for name in RESOURCES],
    )
    db.execute(
        text(
            "insert into opening_hours (tenant_id, weekday, opens, closes)"
            " values (:t, :day, cast(:opens as time), cast(:closes as time))"
        ),
        [{"t": tenant_id, "day": d, "opens": o, "closes": c} for d, o, c in HOURS],
    )
    db.execute(
        text(
            "insert into widgets (public_key, tenant_id, allowed_origins) values (:key, :t, '{}')"
        ),
        {"key": "w_" + secrets.token_urlsafe(18), "t": tenant_id},
    )
    for title, content in NOTES:
        document_id = db.execute(
            text(
                "insert into knowledge_documents (tenant_id, title, content, content_sha256)"
                " values (:t, :title, :content, :hash) returning id"
            ),
            {
                "t": tenant_id,
                "title": title,
                "content": content,
                "hash": hashlib.sha256(content.encode()).digest(),
            },
        ).scalar_one()
        enqueue(
            db,
            "embed_document",
            {"document_id": str(document_id)},
            idempotency_key=str(document_id),
            tenant_id=tenant_id,
        )


def lifetime() -> timedelta:
    return timedelta(hours=get_settings().demo_lifetime_hours)
