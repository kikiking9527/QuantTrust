"""Service layer: domain logic built on SQLAlchemy sessions.

Services are deliberately free of HTTP concerns (no FastAPI imports). The
owner is always injected by the routing layer from server configuration; a
service never reads ``owner_id`` from a request body.
"""

from datetime import datetime, timezone


def as_utc(dt: datetime | None) -> datetime | None:
    """Return an aware UTC datetime, treating naive values as UTC.

    SQLite does not preserve timezone information, so values read back from
    the database can be naive. Normalize them before comparing or serializing.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class DomainError(Exception):
    """Base class for domain-level failures mapped to HTTP by the routes.

    ``extra`` carries additional structured fields (e.g. authorization
    ``reason``) that are surfaced in the error response body.
    """

    def __init__(self, code: str, message: str, status_code: int, **extra: object) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.extra = extra


class NotFoundError(DomainError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(code, message, 404)


class ForbiddenError(DomainError):
    def __init__(self, code: str, message: str, **extra: object) -> None:
        super().__init__(code, message, 403, **extra)


class ConflictError(DomainError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(code, message, 409)


class UnprocessableError(DomainError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(code, message, 422)


__all__ = [
    "DomainError",
    "NotFoundError",
    "ForbiddenError",
    "ConflictError",
    "UnprocessableError",
    "as_utc",
]
