from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("knowledge", views.KnowledgeArticleViewSet, basename="knowledge")

urlpatterns = [
    path("assistant/ask/", views.AskView.as_view()),
    path("assistant/status/", views.StatusView.as_view()),
    path("search/", views.SearchView.as_view()),
    path("", include(router.urls)),
]
