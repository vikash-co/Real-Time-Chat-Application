"""Domain-level exceptions (pure). Mapped to HTTP responses in the presentation layer."""

from __future__ import annotations


class DomainError(Exception):
    """Base class for all domain errors."""

    code: str = "domain_error"


class NotFoundError(DomainError):
    code = "not_found"


class ConflictError(DomainError):
    code = "conflict"


class PermissionDeniedError(DomainError):
    code = "permission_denied"


class ValidationError(DomainError):
    code = "validation_error"
