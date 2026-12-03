from .models import AuditLog


def log_action(actor, action, entity_type, entity_id, details=None):
    """The only way the rest of the code writes to the audit trail."""
    return AuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        details=details or {},
    )
