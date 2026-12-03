from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import User


class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, min_length=8)

    class Meta:
        model = User
        fields = ["id", "username", "first_name", "last_name", "email",
                  "role", "is_active", "password"]

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        if not password:
            raise serializers.ValidationError({"password": "Password is required."})
        user = User(**validated_data)
        user.set_password(password)  # hashes the password, never stored in plain text
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class AgentSerializer(serializers.ModelSerializer):
    """Minimal info a manager needs to assign a request."""
    name = serializers.CharField(source="display_name")

    class Meta:
        model = User
        fields = ["id", "username", "name"]


class LoginSerializer(TokenObtainPairSerializer):
    """Standard JWT login, plus the user's role in the response so React can
    decide which menu items to show. (Security is still enforced by Django.)"""

    def validate(self, attrs):
        # The login form asks for an email. If the value looks like one and
        # matches exactly one account, swap it for that account's username.
        # (Usernames still work too.)
        identifier = attrs.get(self.username_field, "")
        if "@" in identifier:
            matches = list(User.objects.filter(email__iexact=identifier)[:2])
            if len(matches) == 1:
                attrs[self.username_field] = matches[0].username
        data = super().validate(attrs)  # adds "access" and "refresh"
        data["user"] = {
            "id": self.user.id,
            "username": self.user.username,
            "name": self.user.display_name,
            "role": self.user.role,
        }
        return data
