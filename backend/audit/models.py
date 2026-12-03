from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """The single timeline for the whole system.

    Request history, status changes, priority overrides, assignments,
    internal notes and AI-assistant access are all rows in this table.
    A ticket's history is simply: AuditLog filtered by that ticket.
    """

    class Action(models.TextChoices):
        CREATED = "created", "Created"
        IMPORTED = "imported", "Imported"
        UPDATED = "updated", "Details updated"
        STATUS_CHANGED = "status_changed", "Status changed"
        ASSIGNED = "assigned", "Assigned"
        PRIORITY_CHANGED = "priority_changed", "Priority recalculated"
        PRIORITY_OVERRIDDEN = "priority_overridden", "Priority overridden"
        NOTE_ADDED = "note_added", "Internal note added"
        REOPENED = "reopened", "Reopened"
        AI_QUERY = "ai_query", "AI assistant query"

    # null actor = automatic system action (e.g. scheduled priority recalculation)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                              on_delete=models.SET_NULL, related_name="+")
    action = models.CharField(max_length=30, choices=Action.choices)
    entity_type = models.CharField(max_length=20)   # "ticket", "customer", "user", "assistant"
    entity_id = models.CharField(max_length=40)     # primary key as text
    # Free-form facts about the action. Internal notes live here: {"text": "..."}
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["entity_type", "entity_id", "created_at"])]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action} {self.entity_type}:{self.entity_id}"
