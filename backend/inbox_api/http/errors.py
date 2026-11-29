"""Domain errors that become RFC 9457 problems with a stable `type`."""


class ApiError(Exception):
    def __init__(self, status: int, type_: str, title: str, detail: str | None = None) -> None:
        super().__init__(title)
        self.status = status
        self.type = type_
        self.title = title
        self.detail = detail


def not_authenticated() -> ApiError:
    return ApiError(401, "not-authenticated", "Sign in to continue")


def tenant_not_found() -> ApiError:
    # Also what non-members get: a 403 would confirm that the business exists.
    return ApiError(404, "tenant-not-found", "Business not found")


def owners_only() -> ApiError:
    return ApiError(403, "owners-only", "Only owners can do this")
