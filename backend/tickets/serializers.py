from rest_framework import serializers

from accounts.models import User
from customers.models import Customer
from customers.serializers import CustomerSerializer

from .models import SLAPolicy, Ticket
from .selectors import visible_customers
from .services.sla import sla_info


class CustomerListSerializer(CustomerSerializer):
    """Customer plus the number of open tickets *this user* may see."""
    open_tickets = serializers.IntegerField(read_only=True, default=0)

    class Meta(CustomerSerializer.Meta):
        fields = CustomerSerializer.Meta.fields + ["open_tickets"]


class TicketSerializer(serializers.ModelSerializer):
    """Read serializer: a ticket plus the computed, display-ready fields."""
    customer_id = serializers.CharField(source="customer.customer_id")
    customer_pk = serializers.IntegerField(source="customer.pk", read_only=True)   # for links
    customer_name = serializers.CharField(source="customer.name")
    assigned_to_name = serializers.SerializerMethodField()
    sla = serializers.SerializerMethodField()

    class Meta:
        model = Ticket
        fields = [
            "id", "request_code", "customer_id", "customer_pk", "customer_name", "subject",
            "description", "category", "severity", "business_impact",
            "affected_customers", "priority", "priority_score", "priority_reasons",
            "priority_overridden", "assigned_to", "assigned_to_name", "status",
            "sla_deadline", "sla", "resolution", "resolved_at", "reopen_count",
            "created_at", "updated_at",
        ]

    def get_assigned_to_name(self, obj):
        return obj.assigned_to.display_name if obj.assigned_to else None

    def get_sla(self, obj):
        return sla_info(obj)


class TicketCreateSerializer(serializers.Serializer):
    # Customers are identified by their business ID, e.g. "C101".
    customer = serializers.SlugRelatedField(slug_field="customer_id",
                                            queryset=Customer.objects.all())
    subject = serializers.CharField(max_length=200)
    description = serializers.CharField()
    category = serializers.ChoiceField(choices=Ticket.Category.choices)
    severity = serializers.ChoiceField(choices=Ticket.Severity.choices)
    business_impact = serializers.ChoiceField(choices=Ticket.Impact.choices, default="low")
    affected_customers = serializers.IntegerField(min_value=1, default=1)
    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=User.Role.AGENT, is_active=True),
        required=False, allow_null=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Customer scope: an agent may only open tickets for customers they can
        # already see. An out-of-scope customer ID gets the same "does not exist"
        # error as a made-up one, so it does not reveal that the customer exists.
        request = self.context.get("request")
        if request is not None:
            self.fields["customer"].queryset = visible_customers(request.user)


class TicketUpdateSerializer(serializers.Serializer):
    """Fields that may be edited with PATCH. Status, assignment, priority and
    notes have their own endpoints, so each of them is validated and audited."""
    subject = serializers.CharField(max_length=200, required=False)
    description = serializers.CharField(required=False)
    category = serializers.ChoiceField(choices=Ticket.Category.choices, required=False)
    severity = serializers.ChoiceField(choices=Ticket.Severity.choices, required=False)
    business_impact = serializers.ChoiceField(choices=Ticket.Impact.choices, required=False)
    affected_customers = serializers.IntegerField(min_value=1, required=False)


class StatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Ticket.Status.choices)
    resolution = serializers.CharField(required=False, allow_blank=True, default="")


class AssignSerializer(serializers.Serializer):
    assignee = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=User.Role.AGENT, is_active=True),
        allow_null=True)


class PriorityOverrideSerializer(serializers.Serializer):
    priority = serializers.ChoiceField(choices=Ticket.Priority.choices)
    reason = serializers.CharField()


class NoteSerializer(serializers.Serializer):
    text = serializers.CharField()


class ReopenSerializer(serializers.Serializer):
    reason = serializers.CharField()


class SLAPolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = SLAPolicy
        fields = ["id", "priority", "hours"]
