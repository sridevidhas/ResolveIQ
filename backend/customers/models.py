from django.db import models


class Customer(models.Model):
    # Business ID shown to employees, e.g. "C101". Unique, so re-importing a
    # CSV updates the same customer instead of creating a duplicate.
    customer_id = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    company = models.CharField(max_length=120, blank=True)
    account_details = models.CharField(max_length=200, blank=True)  # e.g. "Enterprise plan"
    # Privacy switch: if True, this customer's data is never sent to Claude.
    restrict_external_ai = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["customer_id"]

    def __str__(self):
        return f"{self.customer_id} - {self.name}"
