"""Add fictional knowledge-base articles (safe to run repeatedly)."""
from django.core.management.base import BaseCommand

from assistant.models import KnowledgeArticle

ARTICLES = [
    ("Payment failed or amount deducted but no order", "payment", "payment,checkout,refund,deducted",
     "1. Check the payment gateway status page and the gateway error code in the logs.\n"
     "2. Look up the transaction reference. If the charge succeeded but no order exists, create the order manually and confirm it with the customer.\n"
     "3. If the order cannot be created, start a refund; refunds take 5-7 business days.\n"
     "4. If several customers report the same error, escalate to the payments team and note the affected request IDs."),
    ("Payment shows as pending", "payment", "payment,pending,confirmation",
     "Pending payments are usually waiting for bank confirmation. Wait up to 48 hours, then ask the customer for the transaction reference and check with the payments team. Send a payment confirmation email once settled."),
    ("Password reset email not arriving", "login", "login,password,reset,email",
     "1. Confirm the email address on the account.\n2. Ask the customer to check spam and quarantine folders.\n3. Resend the reset link from the admin console.\n4. If it still does not arrive, check whether the customer's mail domain is blocking our sender."),
    ("Account locked after failed login attempts", "login", "login,locked,account,security",
     "Accounts lock for 30 minutes after five failed attempts. Verify the customer's identity, then unlock the account from the admin console and ask them to reset their password."),
    ("Two-factor codes rejected", "login", "two-factor,2fa,login,authenticator",
     "Most rejected codes are caused by a wrong device clock. Ask the customer to enable automatic time on their phone. If that fails, verify identity and reset the two-factor registration."),
    ("Service unavailable or 503 errors", "outage", "outage,503,unavailable,down",
     "1. Check the internal status dashboard and recent deployments.\n2. If several customers report it, treat it as an incident: notify a manager and link all related request IDs.\n3. Post updates to affected customers every 30 minutes until resolved."),
    ("API rate limit errors (429)", "technical", "api,429,rate limit",
     "Check the customer's plan limit and recent request volume. Short bursts can exceed per-second limits even when daily usage is low. Suggest exponential backoff or request a temporary limit increase."),
    ("Correcting the address on an invoice", "billing", "invoice,address,billing",
     "Update the billing address in the customer's account settings, then reissue the invoice as a corrected copy. Existing paid invoices cannot be edited, only reissued."),
]


class Command(BaseCommand):
    help = "Create demo knowledge-base articles."

    def handle(self, *args, **opts):
        created = 0
        for title, category, tags, content in ARTICLES:
            _, was_created = KnowledgeArticle.objects.get_or_create(
                title=title, defaults={"category": category, "tags": tags, "content": content})
            created += was_created
        self.stdout.write(self.style.SUCCESS(
            f"Knowledge base: {created} created, {len(ARTICLES) - created} already existed."))
