from collections.abc import Callable

import pytest
from sqlalchemy import Engine, text

from tests.conftest import Api

AsUser = Callable[[str], Api]


@pytest.fixture
def ana(as_user: AsUser) -> Api:
    return as_user("ana")


@pytest.fixture
def bea(as_user: AsUser) -> Api:
    return as_user("bea")


def test_an_invited_person_joins_with_the_invited_role(ana: Api, bea: Api) -> None:
    tenant_id = ana.create_tenant()
    token = ana.invite(tenant_id, role="staff")

    preview = bea.post("/invitations:preview", {"token": token})
    accepted = bea.post("/invitations:accept", {"token": token})

    assert preview.json() == {"tenant_name": "Peluquería Ana", "role": "staff", "status": "valid"}
    assert accepted.status_code == 200
    assert accepted.json() == {"tenant_id": tenant_id}
    members = ana.get(f"/tenants/{tenant_id}/members").json()
    assert [(m["user_id"], m["role"], m["email"]) for m in members] == [
        ("ana", "owner", "ana@example.com"),
        ("bea", "staff", "bea@example.com"),
    ]
    assert bea.get("/me").json()["tenants"][0]["role"] == "staff"


def test_the_token_is_shown_once_and_stored_hashed(ana: Api, owner_engine: Engine) -> None:
    tenant_id = ana.create_tenant()
    token = ana.invite(tenant_id)

    with owner_engine.connect() as connection:
        stored = connection.execute(text("select token_hash from invitations")).scalar_one()
    listed = ana.get(f"/tenants/{tenant_id}/invitations").json()

    assert token.encode() not in bytes(stored)
    assert "token" not in listed[0]


def test_accepting_twice_is_harmless_but_a_used_link_does_not_work_for_others(
    ana: Api, bea: Api, as_user: AsUser
) -> None:
    tenant_id = ana.create_tenant()
    token = ana.invite(tenant_id)
    bea.post("/invitations:accept", {"token": token})

    again = bea.post("/invitations:accept", {"token": token})
    other = as_user("carla").post("/invitations:accept", {"token": token})

    assert again.status_code == 200
    assert other.status_code == 410
    assert other.json()["type"] == "invitation-used"


def test_a_revoked_invitation_cannot_be_used(ana: Api, bea: Api) -> None:
    tenant_id = ana.create_tenant()
    token = ana.invite(tenant_id)
    invitation_id = ana.get(f"/tenants/{tenant_id}/invitations").json()[0]["id"]

    assert ana.delete(f"/tenants/{tenant_id}/invitations/{invitation_id}").status_code == 204
    response = bea.post("/invitations:accept", {"token": token})

    assert response.status_code == 410
    assert response.json()["type"] == "invitation-revoked"
    assert ana.get(f"/tenants/{tenant_id}/invitations").json() == []


def test_an_expired_invitation_cannot_be_used(ana: Api, bea: Api, owner_engine: Engine) -> None:
    tenant_id = ana.create_tenant()
    token = ana.invite(tenant_id)
    with owner_engine.begin() as connection:
        connection.execute(text("update invitations set expires_at = now() - interval '1 minute'"))

    assert bea.post("/invitations:preview", {"token": token}).json()["status"] == "expired"
    response = bea.post("/invitations:accept", {"token": token})

    assert response.status_code == 410
    assert response.json()["type"] == "invitation-expired"


def test_an_unknown_token_is_not_found(bea: Api) -> None:
    unknown = {"token": "x" * 43}

    assert bea.post("/invitations:preview", unknown).status_code == 404
    assert bea.post("/invitations:accept", unknown).json()["type"] == "invitation-not-found"


def test_members_cannot_use_a_second_invitation(ana: Api, bea: Api) -> None:
    tenant_id = ana.create_tenant()
    bea.post("/invitations:accept", {"token": ana.invite(tenant_id)})

    response = bea.post("/invitations:accept", {"token": ana.invite(tenant_id)})

    assert response.status_code == 409
    assert response.json()["type"] == "already-a-member"


def test_staff_cannot_manage_the_team(ana: Api, bea: Api) -> None:
    tenant_id = ana.create_tenant()
    bea.post("/invitations:accept", {"token": ana.invite(tenant_id)})

    for response in (
        bea.post(f"/tenants/{tenant_id}/invitations", {"role": "staff"}),
        bea.get(f"/tenants/{tenant_id}/invitations"),
        bea.patch(f"/tenants/{tenant_id}/members/ana", {"role": "staff"}),
        bea.delete(f"/tenants/{tenant_id}/members/ana"),
    ):
        assert response.status_code == 403, response.text
    assert bea.get(f"/tenants/{tenant_id}/members").status_code == 200


def test_owners_remove_people_and_anyone_can_leave(ana: Api, bea: Api, as_user: AsUser) -> None:
    tenant_id = ana.create_tenant()
    carla = as_user("carla")
    bea.post("/invitations:accept", {"token": ana.invite(tenant_id)})
    carla.post("/invitations:accept", {"token": ana.invite(tenant_id)})

    assert ana.delete(f"/tenants/{tenant_id}/members/bea").status_code == 204
    assert carla.delete(f"/tenants/{tenant_id}/members/carla").status_code == 204
    assert bea.get(f"/tenants/{tenant_id}").status_code == 404
    assert [m["user_id"] for m in ana.get(f"/tenants/{tenant_id}/members").json()] == ["ana"]


def test_a_business_always_keeps_an_owner(ana: Api, bea: Api) -> None:
    tenant_id = ana.create_tenant()
    bea.post("/invitations:accept", {"token": ana.invite(tenant_id)})

    leave = ana.delete(f"/tenants/{tenant_id}/members/ana")
    demote = ana.patch(f"/tenants/{tenant_id}/members/ana", {"role": "staff"})

    assert leave.status_code == 409
    assert leave.json()["type"] == "last-owner"
    assert demote.status_code == 409

    # With a second owner, the first one can step down.
    assert ana.patch(f"/tenants/{tenant_id}/members/bea", {"role": "owner"}).status_code == 200
    assert ana.patch(f"/tenants/{tenant_id}/members/ana", {"role": "staff"}).status_code == 200
    assert ana.delete(f"/tenants/{tenant_id}/members/ana").status_code == 204


def test_changing_someone_who_is_not_in_the_team_is_a_404(ana: Api) -> None:
    tenant_id = ana.create_tenant()

    assert ana.patch(f"/tenants/{tenant_id}/members/nobody", {"role": "owner"}).status_code == 404
    assert ana.delete(f"/tenants/{tenant_id}/members/nobody").status_code == 404
