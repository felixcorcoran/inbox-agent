"""One business can never see or touch another's data (decisión 0005).

Checked twice: through the API, and directly in SQL as the `inbox_app` role
with another tenant's context, so a missing `where` in the code would still
be caught by row-level security.
"""

from collections.abc import Callable, Iterator

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError, ProgrammingError

from inbox_api.db import app_transaction
from tests.conftest import Api

AsUser = Callable[[str], Api]

# Every table holding a business's data. A new one must be added here: the
# last test fails if a table with tenant_id is missing RLS.
TENANT_TABLES = {
    "tenants": "id",
    "memberships": "tenant_id",
    "invitations": "tenant_id",
    "services": "tenant_id",
    "resources": "tenant_id",
    "opening_hours": "tenant_id",
    "contacts": "tenant_id",
    "threads": "tenant_id",
    "messages": "tenant_id",
    "widgets": "tenant_id",
    "jobs": "tenant_id",
    "knowledge_documents": "tenant_id",
    "knowledge_chunks": "tenant_id",
    "agent_runs": "tenant_id",
    "drafts": "tenant_id",
    "bookings": "tenant_id",
    "subscriptions": "tenant_id",
}


@pytest.fixture
def two_businesses(as_user: AsUser) -> tuple[str, str]:
    ana, bea = as_user("ana"), as_user("bea")
    tenant_a = ana.create_tenant("Peluquería Ana")
    ana.invite(tenant_a)
    tenant_b = bea.create_tenant("Uñas Bea")
    bea.invite(tenant_b)
    for api, tenant in ((ana, tenant_a), (bea, tenant_b)):
        api.post(f"/tenants/{tenant}/services", {"name": "Corte", "duration_minutes": 30})
        api.post(f"/tenants/{tenant}/resources", {"name": "Silla"})
        api.client.put(
            f"/api/v1/tenants/{tenant}/opening-hours",
            json={"intervals": [{"weekday": 1, "opens": "10:00", "closes": "14:00"}]},
            headers=api.headers,
        )
        key = api.client.put(
            f"/api/v1/tenants/{tenant}/widget", json={"allowed_origins": []}, headers=api.headers
        ).json()["public_key"]
        api.client.post(
            f"/api/v1/widget/{key}/threads",
            json={"name": "Lucía", "email": "lucia@example.com", "body": "Hola"},
        )
    return tenant_a, tenant_b


# ----------------------------------------------------------------- the API


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "", None),
        ("patch", "", {"name": "Mío"}),
        ("get", "/members", None),
        ("patch", "/members/ana", {"role": "staff"}),
        ("delete", "/members/ana", None),
        ("get", "/invitations", None),
        ("post", "/invitations", {"role": "owner"}),
        ("get", "/services", None),
        ("post", "/services", {"name": "x", "duration_minutes": 30}),
        ("get", "/resources", None),
        ("post", "/resources", {"name": "x"}),
        ("get", "/opening-hours", None),
        ("get", "/threads", None),
        ("get", "/widget", None),
        ("post", "/widget:rotate-key", None),
        ("get", "/events", None),
        (
            "get",
            "/availability?service_id=00000000-0000-0000-0000-000000000000&from=2030-01-07",
            None,
        ),
    ],
)
def test_outsiders_get_404_on_every_business_route(
    as_user: AsUser, two_businesses: tuple[str, str], method: str, path: str, body: object
) -> None:
    tenant_a, _ = two_businesses
    bea = as_user("bea")

    call = getattr(bea, method)
    response = call(f"/tenants/{tenant_a}{path}", *([body] if body is not None else []))

    assert response.status_code == 404, response.text
    assert response.json()["type"] == "tenant-not-found"


def test_a_business_that_does_not_exist_looks_the_same(as_user: AsUser) -> None:
    response = as_user("bea").get("/tenants/00000000-0000-0000-0000-000000000000")

    assert response.status_code == 404
    assert response.json()["type"] == "tenant-not-found"


def test_each_user_lists_only_their_businesses(
    as_user: AsUser, two_businesses: tuple[str, str]
) -> None:
    tenant_a, tenant_b = two_businesses

    assert [t["id"] for t in as_user("ana").get("/me").json()["tenants"]] == [tenant_a]
    assert [t["id"] for t in as_user("bea").get("/me").json()["tenants"]] == [tenant_b]
    assert as_user("carla").get("/me").json()["tenants"] == []


# --------------------------------------------------------- the database


@pytest.fixture
def as_bea_in_b(two_businesses: tuple[str, str]) -> Iterator[Connection]:
    _, tenant_b = two_businesses
    with app_transaction(user_id="bea", tenant_id=tenant_b) as connection:
        yield connection


@pytest.mark.parametrize("table", sorted(TENANT_TABLES))
def test_rls_hides_other_tenants_rows(
    table: str, as_bea_in_b: Connection, two_businesses: tuple[str, str]
) -> None:
    tenant_a, _ = two_businesses
    column = TENANT_TABLES[table]

    rows = as_bea_in_b.execute(
        text(f"select count(*) from {table} where {column} = :a"), {"a": tenant_a}
    ).scalar_one()

    assert rows == 0


@pytest.mark.parametrize(
    "statement",
    [
        "update tenants set name = 'x' where id = :a",
        "update memberships set role = 'staff' where tenant_id = :a",
        "delete from memberships where tenant_id = :a",
        "update invitations set revoked_at = now() where tenant_id = :a",
        "update services set active = false where tenant_id = :a",
        "update resources set active = false where tenant_id = :a",
        "delete from opening_hours where tenant_id = :a",
        "update threads set status = 'closed' where tenant_id = :a",
        "update widgets set active = false where tenant_id = :a",
    ],
)
def test_rls_blocks_changes_to_other_tenants_rows(
    statement: str, as_bea_in_b: Connection, two_businesses: tuple[str, str], owner_engine: Engine
) -> None:
    tenant_a, _ = two_businesses

    changed = as_bea_in_b.execute(text(statement), {"a": tenant_a}).rowcount

    assert changed == 0


def test_rls_rejects_rows_written_for_another_tenant(
    as_bea_in_b: Connection, two_businesses: tuple[str, str]
) -> None:
    tenant_a, _ = two_businesses

    with pytest.raises(DBAPIError, match="row-level security"):
        as_bea_in_b.execute(
            text(
                "insert into invitations (tenant_id, role, token_hash, created_by)"
                " values (:a, 'owner', decode(repeat('ab', 32), 'hex'), 'bea')"
            ),
            {"a": tenant_a},
        )


@pytest.mark.parametrize("table", sorted(TENANT_TABLES))
def test_without_a_context_nothing_is_visible(table: str, two_businesses: tuple[str, str]) -> None:
    with app_transaction() as connection:
        rows = connection.execute(text(f"select count(*) from {table}")).scalar_one()

    assert rows == 0


def test_the_app_role_cannot_create_tenants_or_members_directly(
    two_businesses: tuple[str, str],
) -> None:
    for statement in (
        "insert into tenants (name, slug) values ('x', 'xyz')",
        "insert into memberships (tenant_id, user_id, role, display_name, email)"
        " select id, 'bea', 'owner', 'Bea', 'b@e.es' from tenants",
    ):
        with pytest.raises(ProgrammingError, match="permission denied"):
            with app_transaction(user_id="bea") as connection:
                connection.execute(text(statement))


def test_the_app_role_cannot_read_private_signing_keys() -> None:
    with pytest.raises(ProgrammingError, match="permission denied"):
        with app_transaction() as connection:
            connection.execute(text('select "privateKey" from auth.jwks'))


def test_the_app_role_cannot_read_users_or_sessions() -> None:
    for table in ('auth."user"', "auth.session", "auth.account"):
        with pytest.raises(ProgrammingError, match="permission denied"):
            with app_transaction() as connection:
                connection.execute(text(f"select 1 from {table}"))


def test_the_app_role_cannot_bypass_rls(owner_engine: Engine) -> None:
    with owner_engine.connect() as connection:
        bypass, login = connection.execute(
            text("select rolbypassrls, rolcanlogin from pg_roles where rolname = 'inbox_app'")
        ).one()

    assert (bypass, login) == (False, False)


def test_every_table_with_tenant_data_has_rls(owner_engine: Engine) -> None:
    with owner_engine.connect() as connection:
        tables = dict(
            connection.execute(
                text(
                    "select c.relname, c.relrowsecurity from pg_class c"
                    " join pg_namespace n on n.oid = c.relnamespace"
                    " where n.nspname = 'public' and c.relkind = 'r'"
                    " and (exists (select 1 from pg_attribute a where a.attrelid = c.oid"
                    "              and a.attname = 'tenant_id' and not a.attisdropped)"
                    "      or c.relname = 'tenants')"
                )
            ).all()
        )

    assert tables == {name: True for name in TENANT_TABLES}
