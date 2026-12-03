from rest_framework import serializers

from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()
    action_label = serializers.CharField(source="get_action_display", read_only=True)

    class Meta:
        model = AuditLog
        fields = ["id", "action", "action_label", "actor_name", "details", "created_at"]

    def get_actor_name(self, obj):
        return obj.actor.display_name if obj.actor else "System"
