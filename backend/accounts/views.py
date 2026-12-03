from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import User
from .permissions import IsAdmin, IsManagerOrAdmin
from .serializers import AgentSerializer, LoginSerializer, UserSerializer


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer


class MeView(APIView):
    def get(self, request):
        u = request.user
        return Response({"id": u.id, "username": u.username,
                         "name": u.display_name, "role": u.role})


class UserViewSet(viewsets.ModelViewSet):
    """Admin-only user management."""
    queryset = User.objects.order_by("username")
    serializer_class = UserSerializer
    permission_classes = [IsAdmin]
    search_fields = ["username", "first_name", "last_name", "email"]

    @action(detail=False, methods=["get"], permission_classes=[IsManagerOrAdmin])
    def agents(self, request):
        """Active agents, for the 'assign to' dropdown (managers and admins)."""
        agents = User.objects.filter(role=User.Role.AGENT, is_active=True)
        return Response(AgentSerializer(agents.order_by("username"), many=True).data)
