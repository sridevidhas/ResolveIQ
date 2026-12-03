"""Re-run the priority rules on every unresolved ticket.

Priority depends on time (how long a request has waited, whether its SLA has
been breached), so it changes even when nobody touches the ticket. Run this
periodically (cron / Task Scheduler). At larger scale a Celery beat task would
call the same function.

    python manage.py recalculate_priorities
    python manage.py recalculate_priorities --dry-run

Manually overridden priorities are never changed.
"""
from django.core.management.base import BaseCommand
from django.utils import timezone

from audit.models import AuditLog
from audit.services import log_action
from tickets.models import Ticket
from tickets.services.lifecycle import apply_priority


class Command(BaseCommand):
    help = "Recalculate priority for open tickets (time-based SLA conditions)."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true",
                            help="Show what would change without saving.")

    def handle(self, *args, **opts):
        now = timezone.now()
        qs = Ticket.objects.filter(status__in=Ticket.OPEN_STATUSES, priority_overridden=False)
        checked = changed = 0
        for ticket in qs.iterator():
            checked += 1
            old = ticket.priority
            apply_priority(ticket, now)
            if ticket.priority != old:
                changed += 1
                self.stdout.write(f"  {ticket.request_code}: {old} -> {ticket.priority}")
                if not opts["dry_run"]:
                    log_action(None, AuditLog.Action.PRIORITY_CHANGED, "ticket", ticket.pk,
                               {"from": old, "to": ticket.priority,
                                "reasons": ticket.priority_reasons, "auto": True})
            if not opts["dry_run"]:
                # update_fields: refreshes the stored score/reasons but leaves
                # updated_at alone (nobody edited the ticket).
                ticket.save(update_fields=["priority", "priority_score", "priority_reasons"])
        verb = "would change" if opts["dry_run"] else "changed"
        self.stdout.write(self.style.SUCCESS(
            f"Checked {checked} open tickets; priority {verb} on {changed}."))
