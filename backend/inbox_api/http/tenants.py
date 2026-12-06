import hashlib
import re
import secrets
import unicodedata
import uuid
from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Path, Response, status
from psycopg import errors as pg
from pydantic import AfterValidator, BaseModel, Field, StringConstraints
from sqlalchemy import Connection, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from inbox_api.auth import User
from inbox_api.http.deps import CurrentMember, CurrentUser, Role, UserDb
from inbox_api.http.errors import ApiError

router = APIRouter()

MAX_OWNED_TENANTS = 10
SLUG_ATTEMPTS = 5

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


# ---------------------------------------------------------------- models


class TenantSummary(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    timezone: str
    assistant_enabled: bool
    review_replies: bool = Field(
        description="Replies wait for a person; otherwise the assistant sends them itself"
    )
    is_demo: bool
    expires_at: datetime | None
    role: Role


class Me(BaseModel):
    id: str
    email: str
    name: str
    tenants: list[TenantSummary]


class TenantCreate(BaseModel):
    name: Name


def known_timezone(name: str) -> str:
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"unknown time zone: {name}") from exc
    return name


class TenantUpdate(BaseModel):
    name: Name | None = None
    timezone: Annotated[str, AfterValidator(known_timezone)] | None = Field(
        default=None, description="IANA name, e.g. Europe/Madrid or Atlantic/Canary"
    )
    assistant_enabled: bool | None = None
    review_replies: bool | None = None


class MemberOut(BaseModel):
    user_id: str
    display_name: str
    email: str
    role: Role
    joined_at: datetime


class MemberUpdate(BaseModel):
    role: Role


class InvitationCreate(BaseModel):
    role: Role = "staff"


class InvitationOut(BaseModel):
    id: uuid.UUID
    role: Role
    created_at: datetime
    expires_at: datetime


class InvitationCreated(InvitationOut):
    token: str = Field(description="Shown once. Only its hash is stored.")


class InvitationToken(BaseModel):
    token: Annotated[str, StringConstraints(min_length=20, max_length=200)]


class InvitationPreview(BaseModel):
    tenant_name: str
    role: Role
    status: str = Field(description="valid, expired, used or revoked")


class Accepted(BaseModel):
    tenant_id: uuid.UUID


# --------------------------------------------------------------- helpers


def require_account(user: User) -> None:
    """Demo visitors play in their sandbox only: real businesses need an account."""
    if user.is_anonymous:
        raise ApiError(403, "account-required", "Create an account to do this")


def slugify(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")[:32].strip("-")
    return slug if len(slug) >= 3 else f"negocio-{slug}".strip("-")


def token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def raised_by_database(exc: DBAPIError) -> str | None:
    """The message of a `raise exception` in our SQL functions, if that is what failed."""
    orig = exc.orig
    if isinstance(orig, pg.RaiseException):
        return orig.diag.message_primary
    return None


def tenant_summary(db: Connection, tenant_id: uuid.UUID, user_id: str) -> TenantSummary:
    row = db.execute(
        text(
            "select t.id, t.name, t.slug, t.timezone, t.assistant_enabled, t.review_replies,"
            " t.is_demo, t.expires_at, m.role from tenants t"
            " join memberships m on m.tenant_id = t.id and m.user_id = :u"
            " where t.id = :t"
        ),
        {"t": tenant_id, "u": user_id},
    ).one()
    return TenantSummary.model_validate(row._asdict())


# ------------------------------------------------------------- the caller


@router.get("/me")
def me(user: CurrentUser, db: UserDb) -> Me:
    rows = db.execute(
        text(
            "select t.id, t.name, t.slug, t.timezone, t.assistant_enabled, t.review_replies,"
            " t.is_demo, t.expires_at, m.role from memberships m"
            " join tenants t on t.id = m.tenant_id"
            " where m.user_id = app_user_id() order by t.name, t.id"
        )
    ).all()
    return Me(
        id=user.id,
        email=user.email,
        name=user.name,
        tenants=[TenantSummary.model_validate(r._asdict()) for r in rows],
    )


# ---------------------------------------------------------------- tenants


@router.post("/tenants", status_code=status.HTTP_201_CREATED)
def create_tenant(body: TenantCreate, user: CurrentUser, db: UserDb) -> TenantSummary:
    require_account(user)
    owned = db.execute(
        text("select count(*) from memberships where user_id = app_user_id() and role = 'owner'")
    ).scalar_one()
    if owned >= MAX_OWNED_TENANTS:
        raise ApiError(409, "too-many-tenants", f"You can own up to {MAX_OWNED_TENANTS} businesses")

    base = slugify(body.name)
    for attempt in range(SLUG_ATTEMPTS):
        slug = base if attempt == 0 else f"{base}-{secrets.token_hex(2)}"
        try:
            with db.begin_nested():
                tenant_id = db.execute(
                    text("select create_tenant(:name, :slug, :uid, :email, :display)"),
                    {
                        "name": body.name,
                        "slug": slug,
                        "uid": user.id,
                        "email": user.email,
                        "display": user.name,
                    },
                ).scalar_one()
        except IntegrityError as exc:
            if isinstance(exc.orig, pg.UniqueViolation):
                continue  # slug taken: try another
            raise
        return tenant_summary(db, tenant_id, user.id)
    raise ApiError(409, "slug-unavailable", "Could not find a free address for this name")


@router.get("/tenants/{tenant_id}")
def get_tenant(member: CurrentMember, db: UserDb) -> TenantSummary:
    return tenant_summary(db, member.tenant_id, member.user.id)


@router.patch("/tenants/{tenant_id}")
def update_tenant(body: TenantUpdate, member: CurrentMember, db: UserDb) -> TenantSummary:
    member.require_owner()
    db.execute(
        text(
            "update tenants set name = coalesce(:name, name),"
            " timezone = coalesce(:tz, timezone),"
            " assistant_enabled = coalesce(:assistant, assistant_enabled),"
            " review_replies = coalesce(:review, review_replies) where id = :t"
        ),
        {
            "name": body.name,
            "tz": body.timezone,
            "assistant": body.assistant_enabled,
            "review": body.review_replies,
            "t": member.tenant_id,
        },
    )
    return tenant_summary(db, member.tenant_id, member.user.id)


# ---------------------------------------------------------------- members


@router.get("/tenants/{tenant_id}/members")
def list_members(member: CurrentMember, db: UserDb) -> list[MemberOut]:
    rows = db.execute(
        text(
            "select user_id, display_name, email, role, created_at as joined_at"
            " from memberships where tenant_id = :t order by role, display_name, user_id"
        ),
        {"t": member.tenant_id},
    ).all()
    return [MemberOut.model_validate(r._asdict()) for r in rows]


def change_membership(db: Connection, statement: str, params: dict[str, object]) -> int:
    try:
        with db.begin_nested():
            return db.execute(text(statement), params).rowcount
    except DBAPIError as exc:
        if raised_by_database(exc) == "last-owner":
            raise ApiError(409, "last-owner", "A business needs at least one owner") from exc
        raise


@router.patch("/tenants/{tenant_id}/members/{user_id}")
def update_member(
    body: MemberUpdate,
    user_id: Annotated[str, Path(max_length=100)],
    member: CurrentMember,
    db: UserDb,
) -> MemberOut:
    member.require_owner()
    changed = change_membership(
        db,
        "update memberships set role = :role where tenant_id = :t and user_id = :u",
        {"role": body.role, "t": member.tenant_id, "u": user_id},
    )
    if changed == 0:
        raise ApiError(404, "member-not-found", "This person is not in the team")
    row = db.execute(
        text(
            "select user_id, display_name, email, role, created_at as joined_at"
            " from memberships where tenant_id = :t and user_id = :u"
        ),
        {"t": member.tenant_id, "u": user_id},
    ).one()
    return MemberOut.model_validate(row._asdict())


@router.delete("/tenants/{tenant_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    user_id: Annotated[str, Path(max_length=100)], member: CurrentMember, db: UserDb
) -> Response:
    # Owners remove anyone; everyone can leave.
    if user_id != member.user.id:
        member.require_owner()
    changed = change_membership(
        db,
        "delete from memberships where tenant_id = :t and user_id = :u",
        {"t": member.tenant_id, "u": user_id},
    )
    if changed == 0:
        raise ApiError(404, "member-not-found", "This person is not in the team")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------ invitations


@router.post("/tenants/{tenant_id}/invitations", status_code=status.HTTP_201_CREATED)
def create_invitation(
    body: InvitationCreate, member: CurrentMember, db: UserDb
) -> InvitationCreated:
    member.require_owner()
    token = secrets.token_urlsafe(32)
    row = db.execute(
        text(
            "insert into invitations (tenant_id, role, token_hash, created_by)"
            " values (:t, :role, :hash, :by)"
            " returning id, role, created_at, expires_at"
        ),
        {"t": member.tenant_id, "role": body.role, "hash": token_hash(token), "by": member.user.id},
    ).one()
    return InvitationCreated(token=token, **row._asdict())


@router.get("/tenants/{tenant_id}/invitations")
def list_invitations(member: CurrentMember, db: UserDb) -> list[InvitationOut]:
    member.require_owner()
    rows = db.execute(
        text(
            "select id, role, created_at, expires_at from invitations"
            " where tenant_id = :t and accepted_at is null and revoked_at is null"
            " and expires_at > now() order by created_at desc"
        ),
        {"t": member.tenant_id},
    ).all()
    return [InvitationOut.model_validate(r._asdict()) for r in rows]


@router.delete(
    "/tenants/{tenant_id}/invitations/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT
)
def revoke_invitation(invitation_id: uuid.UUID, member: CurrentMember, db: UserDb) -> Response:
    member.require_owner()
    changed = db.execute(
        text(
            "update invitations set revoked_at = now()"
            " where tenant_id = :t and id = :id and accepted_at is null and revoked_at is null"
        ),
        {"t": member.tenant_id, "id": invitation_id},
    ).rowcount
    if changed == 0:
        raise ApiError(404, "invitation-not-found", "No pending invitation with this id")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# Tokens travel in the body, never in the URL, so they stay out of logs.
@router.post("/invitations:preview")
def preview_invitation(body: InvitationToken, user: CurrentUser, db: UserDb) -> InvitationPreview:
    row = db.execute(
        text("select * from preview_invitation(:hash)"), {"hash": token_hash(body.token)}
    ).one_or_none()
    if row is None:
        raise ApiError(404, "invitation-not-found", "This invitation link is not valid")
    return InvitationPreview.model_validate(row._asdict())


INVITATION_PROBLEMS = {
    "invitation-not-found": (404, "This invitation link is not valid"),
    "invitation-revoked": (410, "This invitation was cancelled"),
    "invitation-used": (410, "This invitation has already been used"),
    "invitation-expired": (410, "This invitation has expired"),
    "already-a-member": (409, "You are already in this team"),
}


@router.post("/invitations:accept")
def accept_invitation(body: InvitationToken, user: CurrentUser, db: UserDb) -> Accepted:
    require_account(user)
    try:
        with db.begin_nested():
            tenant_id = db.execute(
                text("select accept_invitation(:hash, :uid, :email, :display)"),
                {
                    "hash": token_hash(body.token),
                    "uid": user.id,
                    "email": user.email,
                    "display": user.name,
                },
            ).scalar_one()
    except DBAPIError as exc:
        reason = raised_by_database(exc)
        if reason in INVITATION_PROBLEMS:
            code, title = INVITATION_PROBLEMS[reason]
            raise ApiError(code, reason, title) from exc
        raise
    return Accepted(tenant_id=tenant_id)
