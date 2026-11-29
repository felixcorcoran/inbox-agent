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
TENANT_TABLES = {"memberships": "tenant_id", "invitations": "tenant_id", "tenants": "id"}


@pytest.fixture
def two_businesses(as_user: AsUser) -> tuple[str, str]:
    ana, bea = as_user("ana"), as_user("bea")
    tenant_a = ana.create_tenant("Peluquería Ana")
    ana.invite(tenant_a)
    tenant_b = bea.create_tenant("Uñas Bea")
    bea.invite(tenant_b)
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
