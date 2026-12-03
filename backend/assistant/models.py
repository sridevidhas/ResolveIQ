from django.conf import settings
from django.db import models

from tickets.models import Ticket


class KnowledgeArticle(models.Model):
    """A simple FAQ / troubleshooting article. Company knowledge, not customer
    data, so every employee can read it. The Copilot can cite these."""
    title = models.CharField(max_length=200, unique=True)
    category = models.CharField(max_length=20, choices=Ticket.Category.choices,
                                default=Ticket.Category.GENERAL)
    content = models.TextField()
    tags = models.CharField(max_length=200, blank=True, help_text="comma separated")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title
