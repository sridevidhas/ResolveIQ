"""HTTP layer. Each view: check role -> scope with visible_tickets/customers ->
call a service -> return JSON. No business rules live here."""
from django.db.models import Case, Count, IntegerField, Q, Value, When
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdmin, IsManagerOrAdmin
from audit.models import AuditLog
from audit.serializers import AuditLogSerializer
from customers.serializers import CustomerSerializer

from .models import SLAPolicy, Ticket
from .selectors import visible_customers, visible_tickets
from .serializers import (AssignSerializer, CustomerListSerializer, NoteSerializer,
                          PriorityOverrideSerializer, ReopenSerializer, SLAPolicySerializer,
                          StatusSerializer, TicketCreateSerializer, TicketSerializer,
                          TicketUpdateSerializer)
from .services import (assignment, duplicates, escalation, insights, lifecycle, reports,
                       similarity, stats)
from .services.sla import at_risk_q, breached_q, on_track_q, open_q

PRIORITY_RANK = Case(
    When(priority="critical", then=Value(0)), When(priority="high", then=Value(1)),
    When(priority="medium", then=Value(2)), default=Value(3),
    output_field=IntegerField(),
)


def run(service_call):
    """Turn a business-rule error into a clean HTTP 400."""
    try:
        return service_call()
    except lifecycle.LifecycleError as exc:
        raise ValidationError({"detail": str(exc)})


class TicketViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin,
                    mixins.CreateModelMixin, mixins.UpdateModelMixin,
                    viewsets.GenericViewSet):
    serializer_class = TicketSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    search_fields = ["request_code", "subject", "description",
                     "customer__customer_id", "customer__name"]
    ordering_fields = ["created_at", "updated_at", "sla_deadline", "priority_rank"]
    ordering = ["priority_rank", "sla_deadline"]   # most urgent first by default

    def get_queryset(self):
        # The ONLY source of tickets: scoped by role. get_object() uses this too,
        # so an agent asking for another agent's ticket gets 404, not the data.
        qs = visible_tickets(self.request.user).annotate(priority_rank=PRIORITY_RANK)
        p = self.request.query_params
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        if p.get("priority"):
            qs = qs.filter(priority=p["priority"])
        if p.get("category"):
            qs = qs.filter(category=p["category"])
        if p.get("customer"):
            qs = qs.filter(customer__customer_id=p["customer"])
        if p.get("assigned_to") == "unassigned":
            qs = qs.filter(assigned_to__isnull=True)
        elif p.get("assigned_to"):
            qs = qs.filter(assigned_to_id=p["assigned_to"])
        if p.get("open") == "true":
            qs = qs.filter(open_q())
        if p.get("sla") == "breached":
            qs = qs.filter(breached_q())
        elif p.get("sla") == "at_risk":
            qs = qs.filter(at_risk_q())
        elif p.get("sla") == "on_track":
            qs = qs.filter(on_track_q())
        elif p.get("sla") == "critical_or_breached":
            qs = qs.filter(open_q() & (Q(priority="critical") | breached_q()))
        return qs

    def create(self, request, *args, **kwargs):
        s = TicketCreateSerializer(data=request.data, context={"request": request})
        s.is_valid(raise_exception=True)
        data = s.validated_data
        # Agents can only create tickets for themselves (assigning to someone
        # else would hand over work they could then no longer see).
        if request.user.role == "agent" and data.get("assigned_to") not in (None, request.user):
            raise PermissionDenied("Agents can only create requests assigned to themselves.")
        ticket = lifecycle.create_ticket(request.user, **data)
        return Response(TicketSerializer(ticket).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        ticket = self.get_object()
        s = TicketUpdateSerializer(data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        ticket = lifecycle.update_details(ticket, request.user, s.validated_data)
        return Response(TicketSerializer(ticket).data)

    # -- lifecycle actions (each is audited inside the service) --------------
    @action(detail=True, methods=["post"])
    def set_status(self, request, pk=None):
        ticket, s = self.get_object(), StatusSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        run(lambda: lifecycle.change_status(ticket, request.user,
                                            s.validated_data["status"],
                                            s.validated_data["resolution"]))
        return Response(TicketSerializer(ticket).data)

    @action(detail=True, methods=["post"], permission_classes=[IsManagerOrAdmin])
    def assign(self, request, pk=None):
        ticket, s = self.get_object(), AssignSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        run(lambda: lifecycle.assign_ticket(ticket, request.user, s.validated_data["assignee"]))
        return Response(TicketSerializer(ticket).data)

    @action(detail=True, methods=["post"], permission_classes=[IsManagerOrAdmin])
    def override_priority(self, request, pk=None):
        ticket, s = self.get_object(), PriorityOverrideSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        run(lambda: lifecycle.override_priority(ticket, request.user,
                                                s.validated_data["priority"],
                                                s.validated_data["reason"]))
        return Response(TicketSerializer(ticket).data)

    @action(detail=True, methods=["post"])
    def notes(self, request, pk=None):
        ticket, s = self.get_object(), NoteSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        run(lambda: lifecycle.add_note(ticket, request.user, s.validated_data["text"]))
        return Response({"detail": "Note added."}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def reopen(self, request, pk=None):
        ticket, s = self.get_object(), ReopenSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        run(lambda: lifecycle.reopen_ticket(ticket, request.user, s.validated_data["reason"]))
        return Response(TicketSerializer(ticket).data)

    @action(detail=True, methods=["get"], permission_classes=[IsManagerOrAdmin])
    def recommend_agent(self, request, pk=None):
        """Suggests agents by workload and category experience. Read-only: the
        manager approves by calling the normal assign endpoint."""
        return Response(assignment.recommend_agents(self.get_object()))

    @action(detail=True, methods=["get"])
    def insights(self, request, pk=None):
        """Related tickets, possible duplicates and recommended next actions.
        Comparisons only use tickets this user may see."""
        ticket = self.get_object()
        related, dups = insights.related_tickets(ticket, visible_tickets(request.user))
        pack = lambda rows: [{"similarity": r["similarity"], "same_customer": r["same_customer"],
                              "ticket": TicketSerializer(r["ticket"]).data} for r in rows]
        return Response({"related": pack(related), "duplicates": pack(dups),
                         "next_actions": insights.next_actions(ticket, related + dups)})

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        ticket = self.get_object()   # permission check happens here
        logs = AuditLog.objects.filter(entity_type="ticket", entity_id=str(ticket.pk))
        return Response(AuditLogSerializer(logs.select_related("actor"), many=True).data)


class CustomerViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin,
                      mixins.CreateModelMixin, mixins.UpdateModelMixin,
                      viewsets.GenericViewSet):
    """Customer API. It lives in `tickets` (not `customers`) because its access
    rule is derived from visible_tickets - keeping the dependency one-way."""
    serializer_class = CustomerSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    search_fields = ["customer_id", "name", "email", "company"]
    ordering = ["customer_id"]

    def get_queryset(self):
        user = self.request.user
        qs = visible_customers(user)
        if self.action == "list":
            # Open tickets counted only among the tickets this user may see.
            qs = qs.annotate(open_tickets=Count(
                "tickets", filter=Q(tickets__status__in=Ticket.OPEN_STATUSES,
                                    tickets__pk__in=visible_tickets(user).values("pk"))))
        return qs

    def get_serializer_class(self):
        return CustomerListSerializer if self.action == "list" else CustomerSerializer

    def get_permissions(self):
        if self.action in ("create", "partial_update"):
            return [IsManagerOrAdmin()]
        return super().get_permissions()

    @action(detail=True, methods=["get"], url_path="360")
    def customer_360(self, request, pk=None):
        customer = self.get_object()   # 404 if the user may not see this customer
        # Stats and timeline use ONLY the tickets this user may see.
        tickets = visible_tickets(request.user).filter(customer=customer)
        open_tickets = tickets.filter(open_q())
        counts = tickets.aggregate(
            total=Count("id"),
            open=Count("id", filter=Q(status__in=Ticket.OPEN_STATUSES)),
            resolved=Count("id", filter=Q(status__in=Ticket.DONE_STATUSES)),
            critical_open=Count("id", filter=Q(status__in=Ticket.OPEN_STATUSES,
                                               priority="critical")),
        )
        history_tickets = tickets.exclude(open_q()).order_by("-created_at")[:50]
        ticket_ids = [str(i) for i in tickets.values_list("pk", flat=True)]
        recent = AuditLog.objects.filter(entity_type="ticket", entity_id__in=ticket_ids)[:15]
        return Response({
            "customer": CustomerSerializer(customer).data,
            "counts": counts,
            "unresolved": TicketSerializer(open_tickets.order_by("sla_deadline"), many=True).data,
            "history": TicketSerializer(history_tickets, many=True).data,
            "recent_activity": AuditLogSerializer(recent.select_related("actor"), many=True).data,
            "scope_note": ("Showing only the requests you are authorised to view."
                           if request.user.role == "agent" else "Showing all requests."),
        })


class DashboardView(APIView):
    def get(self, request):
        return Response(stats.dashboard_stats(request.user))


class RiskRadarView(APIView):
    def get(self, request):
        data = stats.risk_radar(request.user)
        return Response({name: {"count": s["count"],
                                "tickets": TicketSerializer(s["tickets"], many=True).data}
                         for name, s in data.items()})


class WorkloadView(APIView):
    def get(self, request):
        return Response(stats.workload(request.user))


class RecurringIssuesView(APIView):
    def get(self, request):
        # Scoped input: groups are built only from tickets this user may see.
        issues = similarity.find_recurring_issues(visible_tickets(request.user))
        return Response([{
            "category": i["category"], "category_label": i["category_label"],
            "count": i["count"], "customer_count": i["customer_count"],
            "request_codes": [t.request_code for t in i["tickets"]],
            "tickets": TicketSerializer(i["tickets"], many=True).data,
            "suggestion": i["suggestion"],
        } for i in issues])


class ReportsView(APIView):
    def get(self, request):
        try:
            days = min(max(int(request.query_params.get("days", 30)), 7), 90)
        except ValueError:
            days = 30
        return Response(reports.reports(request.user, days))


class BriefingView(APIView):
    def get(self, request):
        return Response(reports.briefing(request.user))


class ActivityView(APIView):
    """Audit feed. Managers/admins see everything; an agent sees activity on
    their own tickets plus their own Copilot queries."""

    def get(self, request):
        user, p = request.user, request.query_params
        logs = AuditLog.objects.select_related("actor")
        if user.role not in ("admin", "manager"):
            ids = [str(i) for i in visible_tickets(user).values_list("pk", flat=True)]
            logs = logs.filter(Q(entity_type="ticket", entity_id__in=ids)
                               | Q(entity_type="assistant", actor=user))
        if p.get("action"):
            logs = logs.filter(action=p["action"])
        if p.get("search"):
            term = p["search"]
            ids = [str(i) for i in visible_tickets(user).filter(
                Q(request_code__icontains=term) | Q(customer__customer_id__icontains=term)
            ).values_list("pk", flat=True)]
            logs = logs.filter(Q(entity_type="ticket", entity_id__in=ids)
                               | Q(actor__username__icontains=term))
        paginator = PageNumberPagination()
        paginator.page_size = 25
        page = paginator.paginate_queryset(logs, request)
        tickets = {str(t.pk): t for t in Ticket.objects.select_related("customer").filter(
            pk__in=[l.entity_id for l in page if l.entity_type == "ticket"])}
        rows = []
        for log in page:
            t = tickets.get(log.entity_id) if log.entity_type == "ticket" else None
            rows.append({**AuditLogSerializer(log).data, "entity_type": log.entity_type,
                         "ticket_id": t.pk if t else None,
                         "ticket_code": t.request_code if t else None,
                         "ticket_subject": t.subject if t else None,
                         "customer_id": t.customer.customer_id if t else None})
        return paginator.get_paginated_response(rows)


class DuplicatesView(APIView):
    def get(self, request):
        pairs = duplicates.find_duplicates(visible_tickets(request.user))
        return Response([{
            "similarity": p["similarity"],
            "tickets": TicketSerializer(p["tickets"], many=True).data,
        } for p in pairs])


class EscalationsView(APIView):
    """Tickets flagged for manager attention (flags only - nothing is changed)."""
    permission_classes = [IsManagerOrAdmin]

    def get(self, request):
        rows = escalation.escalation_candidates(visible_tickets(request.user))
        return Response([{
            "level": r["level"], "reasons": r["reasons"],
            "ticket": TicketSerializer(r["ticket"]).data,
        } for r in rows])


class SLAPolicyViewSet(viewsets.ModelViewSet):
    """Admin-configurable SLA targets."""
    queryset = SLAPolicy.objects.order_by("hours")
    serializer_class = SLAPolicySerializer
    permission_classes = [IsAdmin]
    pagination_class = None
