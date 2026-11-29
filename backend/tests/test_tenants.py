from collections.abc import Callable

from tests.conftest import Api

AsUser = Callable[[str], Api]


def test_creating_a_business_makes_you_its_owner(as_user: AsUser) -> None:
    ana = as_user("ana")

    response = ana.post("/tenants", {"name": "  Peluquería Ana  "})

    assert response.status_code == 201
    tenant = response.json()
    assert tenant["name"] == "Peluquería Ana"
    assert tenant["slug"] == "peluqueria-ana"
    assert tenant["role"] == "owner"
    assert ana.get("/me").json()["tenants"] == [tenant]


def test_two_businesses_with_the_same_name_get_different_slugs(as_user: AsUser) -> None:
    first = as_user("ana").post("/tenants", {"name": "Uñas Sol"}).json()
    second = as_user("bea").post("/tenants", {"name": "Uñas Sol"}).json()

    assert first["slug"] == "unas-sol"
    assert second["slug"].startswith("unas-sol-")


def test_names_are_required_and_bounded(as_user: AsUser) -> None:
    ana = as_user("ana")

    assert ana.post("/tenants", {"name": "   "}).status_code == 422
    assert ana.post("/tenants", {"name": "x" * 121}).status_code == 422


def test_a_user_can_own_at_most_ten_businesses(as_user: AsUser) -> None:
    ana = as_user("ana")
    for n in range(10):
        ana.create_tenant(f"Negocio {n}")

    response = ana.post("/tenants", {"name": "Uno más"})

    assert response.status_code == 409
    assert response.json()["type"] == "too-many-tenants"


def test_only_owners_rename_the_business(as_user: AsUser) -> None:
    ana, bea = as_user("ana"), as_user("bea")
    tenant_id = ana.create_tenant()
    bea.post("/invitations:accept", {"token": ana.invite(tenant_id)})

    denied = bea.patch(f"/tenants/{tenant_id}", {"name": "Otro"})
    renamed = ana.patch(f"/tenants/{tenant_id}", {"name": "Salón Ana"})

    assert denied.status_code == 403
    assert denied.json()["type"] == "owners-only"
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Salón Ana"
