"""Request dependencies: the caller, their transaction, and their role in a business."""

import logging
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated, Literal

from fastapi import Depends, Header, Path
from sqlalchemy import Connection, text

from inbox_api.auth import InvalidToken, User, verify_token
from inbox_api.db import app_transaction, set_tenant
from inbox_api.http.errors import not_authenticated, owners_only, tenant_not_found

log = logging.getLogger(__name__)

Role = Literal["owner", "staff"]


def current_user(authorization: Annotated[str | None, Header()] = None) -> User:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise not_authenticated()
    try:
        return verify_token(token)
    except InvalidToken as exc:
        log.info("rejected token: %s", exc)
        raise not_authenticated() from exc


CurrentUser = Annotated[User, Depends(current_user)]


def user_transaction(user: CurrentUser) -> Iterator[Connection]:
    with app_transaction(user_id=user.id) as connection:
        yield connection


# scope="function": commit (or roll back) before the response is sent, so a
# client never sees success for a write that then fails to commit.
UserDb = Annotated[Connection, Depends(user_transaction, scope="function")]


@dataclass(frozen=True)
class Member:
    user: User
    tenant_id: uuid.UUID
    role: Role

    def require_owner(self) -> None:
        if self.role != "owner":
            raise owners_only()


def current_member(
    tenant_id: Annotated[uuid.UUID, Path()], user: CurrentUser, db: UserDb
) -> Member:
    """The caller's membership in the business named in the URL, checked now."""
    set_tenant(db, str(tenant_id))
    role = db.execute(
        text("select role from memberships where tenant_id = :t and user_id = :u"),
        {"t": tenant_id, "u": user.id},
    ).scalar_one_or_none()
    if role is None:
        raise tenant_not_found()
    return Member(user=user, tenant_id=tenant_id, role=role)


CurrentMember = Annotated[Member, Depends(current_member)]
