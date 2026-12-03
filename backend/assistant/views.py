from django.db.models import Q
from rest_framework import serializers, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsManagerOrAdmin
from audit.models import AuditLog
from audit.services import log_action

from tickets.selectors import visible_customers, visible_tickets

from . import llm, service
from .models import KnowledgeArticle
from .serializers import KnowledgeArticleSerializer


class AskSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=500, trim_whitespace=True)


class AskView(APIView):
    """POST {"question": "..."} -> answer + evidence. JWT required (the global
    default); permissions are applied inside the service via visible_tickets."""

    def post(self, request):
        s = AskSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return Response(service.ask(request.user, s.validated_data["question"]))


class SearchView(APIView):
    """Global search across tickets, customers and knowledge articles. Tickets and
    customers come from the user's visible sets, so nothing out of scope appears."""

    def get(self, request):
        q = request.query_params.get("q", "").strip()
        if len(q) < 2:
            return Response({"tickets": [], "customers": [], "articles": []})
        tickets = visible_tickets(request.user).filter(
            Q(request_code__icontains=q) | Q(subject__icontains=q)
            | Q(customer__customer_id__icontains=q) | Q(customer__name__icontains=q)
        ).order_by("-updated_at")[:6]
        customers = visible_customers(request.user).filter(
            Q(customer_id__icontains=q) | Q(name__icontains=q) | Q(company__icontains=q)
            | Q(email__icontains=q))[:6]
        articles = KnowledgeArticle.objects.filter(
            Q(title__icontains=q) | Q(tags__icontains=q) | Q(content__icontains=q))[:6]
        return Response({
            "tickets": [{"id": t.pk, "request_code": t.request_code, "subject": t.subject,
                         "customer_id": t.customer.customer_id, "status": t.status} for t in tickets],
            "customers": [{"id": c.pk, "customer_id": c.customer_id, "name": c.name,
                           "company": c.company} for c in customers],
            "articles": [{"id": a.pk, "title": a.title, "category": a.category} for a in articles],
        })


class StatusView(APIView):
    """Lets the UI show whether external AI is on. Reveals nothing else."""

    def get(self, request):
        return Response({"external_ai_enabled": llm.is_configured(),
                         "supported_questions": service.SUPPORTED})


class KnowledgeArticleViewSet(viewsets.ModelViewSet):
    """Any signed-in employee can read, search, add and edit articles.
    Only managers and admins can delete them."""
    serializer_class = KnowledgeArticleSerializer
    search_fields = ["title", "content", "tags"]
    ordering_fields = ["title", "updated_at"]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = KnowledgeArticle.objects.select_related("created_by")
        category = self.request.query_params.get("category")
        return qs.filter(category=category) if category else qs

    def get_permissions(self):
        if self.action == "destroy":
            return [IsManagerOrAdmin()]
        return super().get_permissions()

    def perform_create(self, serializer):
        article = serializer.save(created_by=self.request.user)
        log_action(self.request.user, AuditLog.Action.CREATED, "knowledge", article.pk,
                   {"title": article.title})

    def perform_update(self, serializer):
        article = serializer.save()
        log_action(self.request.user, AuditLog.Action.UPDATED, "knowledge", article.pk,
                   {"title": article.title})
