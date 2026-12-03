from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("tickets", views.TicketViewSet, basename="ticket")
router.register("customers", views.CustomerViewSet, basename="customer")
router.register("sla-policies", views.SLAPolicyViewSet, basename="sla-policy")

urlpatterns = [
    path("dashboard/", views.DashboardView.as_view()),
    path("sla/risk-radar/", views.RiskRadarView.as_view()),
    path("workload/", views.WorkloadView.as_view()),
    path("recurring-issues/", views.RecurringIssuesView.as_view()),
    path("reports/", views.ReportsView.as_view()),
    path("briefing/", views.BriefingView.as_view()),
    path("activity/", views.ActivityView.as_view()),
    path("duplicates/", views.DuplicatesView.as_view()),
    path("escalations/", views.EscalationsView.as_view()),
    path("", include(router.urls)),
]
