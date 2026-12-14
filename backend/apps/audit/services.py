import logging

from .models import AuditLog

logger = logging.getLogger(__name__)
SENSITIVE = ("password", "token", "secret", "key", "authorization")


def client_ip(request):
    if request is None:
        return None
    return request.META.get("REMOTE_ADDR") or None


def _clean(meta: dict | None) -> dict:
    return {k: v for k, v in (meta or {}).items() if not any(s in k.lower() for s in SENSITIVE)}


def record(request, action: str, resource: str = "", metadata: dict | None = None, user=None) -> None:
    """Write an audit event. Never raises: auditing must not break the user's request."""
    try:
        actor = user or (getattr(request, "user", None) if request is not None else None)
        if actor is not None and not getattr(actor, "is_authenticated", False):
            actor = None
        AuditLog.objects.create(
            user=actor,
            username=getattr(actor, "username", "") if actor else (metadata or {}).get("identifier", "")[:150],
            action=action,
            resource=str(resource)[:200],
            ip_address=client_ip(request),
            metadata=_clean(metadata),
        )
    except Exception:  # noqa: BLE001
        logger.exception("Failed to write audit log")
