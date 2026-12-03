from rest_framework import serializers

from .models import Customer


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ["id", "customer_id", "name", "email", "phone", "company",
                  "account_details", "restrict_external_ai", "created_at"]
        read_only_fields = ["created_at"]
