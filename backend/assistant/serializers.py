from rest_framework import serializers

from .models import KnowledgeArticle


class KnowledgeArticleSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = KnowledgeArticle
        fields = ["id", "title", "category", "content", "tags",
                  "created_by_name", "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at"]

    def get_created_by_name(self, obj):
        return obj.created_by.display_name if obj.created_by else None
