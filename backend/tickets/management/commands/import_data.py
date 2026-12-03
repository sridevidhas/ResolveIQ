"""Import customers and tickets from CSV or Excel (.xlsx) into MySQL.

    python manage.py import_data --customers data/sample_customers.csv \\
                                 --requests  data/sample_requests.csv
    python manage.py import_data ... --dry-run        # validate, write nothing
    python manage.py import_data ... --skip-existing  # never update existing rows

Rules:
  * Rows are matched on their business keys (customer_id, request_id), which
    are UNIQUE in the database, so importing the same file twice never
    creates duplicates - the second run reports "unchanged".
  * Everything is validated first. If ANY row is invalid, NOTHING is written
    and every problem is listed with its row number.
  * Priority is always calculated by the Python rules. A "priority" column is
    accepted but ignored (the summary says how many differed).
"""
import csv
from datetime import datetime, timedelta, timezone as dt_timezone
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import dateparse, timezone

from accounts.models import User
from audit.models import AuditLog
from audit.services import log_action
from customers.models import Customer
from tickets.models import Ticket
from tickets.services.lifecycle import apply_priority
from tickets.services.sla import deadline_for, get_sla_hours

TICKET_FIELDS = ["customer", "subject", "description", "category", "severity",
                 "business_impact", "affected_customers", "assigned_to", "status",
                 "sla_deadline", "resolution", "reopen_count", "created_at"]
CUSTOMER_FIELDS = ["name", "email", "phone", "company", "account_details",
                   "restrict_external_ai"]


class _DryRunRollback(Exception):
    pass


# ----------------------------------------------------------------- reading
def read_rows(path):
    """Rows as dicts with lower-case keys; supports .csv and .xlsx."""
    path = Path(path)
    if not path.exists():
        raise CommandError(f"File not found: {path}")
    if path.suffix.lower() == ".csv":
        with open(path, encoding="utf-8-sig", newline="") as f:
            raw = list(csv.DictReader(f))
    elif path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook   # only needed for Excel files
        sheet = load_workbook(path, read_only=True, data_only=True).active
        rows = sheet.iter_rows(values_only=True)
        header = [str(h).strip() if h is not None else "" for h in next(rows)]
        raw = [dict(zip(header, r)) for r in rows if any(c is not None for c in r)]
    else:
        raise CommandError(f"Unsupported file type '{path.suffix}' (use .csv or .xlsx)")

    cleaned = []
    for row in raw:
        cleaned.append({(k or "").strip().lower(): (v.strip() if isinstance(v, str) else v)
                        for k, v in row.items()})
    return cleaned


def _text(row, key):
    v = row.get(key)
    return "" if v is None else str(v).strip()


def _bool(value):
    return str(value).strip().lower() in ("1", "true", "yes", "y")


def _datetime(value):
    if value in (None, ""):
        return None
    if not isinstance(value, datetime):
        value = dateparse.parse_datetime(str(value))
        if value is None:
            raise ValueError("not a valid ISO date-time")
    if timezone.is_naive(value):
        value = value.replace(tzinfo=dt_timezone.utc)
    return value


def _choice(value, choices_cls, default=None):
    """Accept the stored value ('in_progress') or the label ('In Progress')."""
    v = str(value or "").strip().lower().replace(" ", "_")
    if not v and default:
        return default
    for stored, label in choices_cls.choices:
        if v in (stored, label.lower().replace(" ", "_")):
            return stored
    raise ValueError(f"'{value}' is not one of {list(choices_cls.values)}")


# --------------------------------------------------------------- the command
class Command(BaseCommand):
    help = "Import customers and support requests from CSV/Excel."

    def add_arguments(self, parser):
        parser.add_argument("--customers", help="customers .csv/.xlsx")
        parser.add_argument("--requests", help="support requests .csv/.xlsx")
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--skip-existing", action="store_true")

    def handle(self, *args, **opts):
        if not opts["customers"] and not opts["requests"]:
            raise CommandError("Give --customers and/or --requests.")
        customer_rows = read_rows(opts["customers"]) if opts["customers"] else []
        request_rows = read_rows(opts["requests"]) if opts["requests"] else []

        errors = []
        customers = self.validate_customers(customer_rows, errors)
        tickets = self.validate_requests(request_rows, set(customers), errors)

        if errors:
            self.stdout.write(self.style.ERROR(f"{len(errors)} problem(s) found:"))
            for e in errors[:40]:
                self.stdout.write(f"  - {e}")
            raise CommandError("Import rejected: NOTHING was written. Fix the file and retry.")

        try:
            with transaction.atomic():
                stats = self.write(customers, tickets, opts["skip_existing"])
                if opts["dry_run"]:
                    raise _DryRunRollback
        except _DryRunRollback:
            self.stdout.write("DRY RUN - nothing was saved. Result if run for real:")

        for name, s in stats.items():
            self.stdout.write(f"  {name:<10} created {s['created']:>3} | updated {s['updated']:>3} "
                              f"| unchanged {s['unchanged']:>3} | skipped {s['skipped']:>3}")
        if stats["tickets"].get("priority_differs"):
            self.stdout.write(f"  note: {stats['tickets']['priority_differs']} file priorities "
                              "differed from the rule-based result (rules win).")
        self.stdout.write(self.style.SUCCESS("Import finished."))

    # ---------------------------------------------------------- validation
    def validate_customers(self, rows, errors):
        result = {}
        for n, row in enumerate(rows, start=2):   # row 1 is the header
            code = _text(row, "customer_id")
            if not code or not _text(row, "name"):
                errors.append(f"customers row {n}: customer_id and name are required")
                continue
            if code in result:
                errors.append(f"customers row {n}: duplicate customer_id {code} in file")
                continue
            result[code] = {
                "name": _text(row, "name"), "email": _text(row, "email"),
                "phone": _text(row, "phone"), "company": _text(row, "company"),
                "account_details": _text(row, "account_details"),
                "restrict_external_ai": _bool(row.get("restrict_external_ai")),
            }
        return result

    def validate_requests(self, rows, file_customer_codes, errors):
        known = file_customer_codes | set(Customer.objects.values_list("customer_id", flat=True))
        agents = {u.username: u for u in User.objects.filter(role=User.Role.AGENT)}
        seen, result = set(), []
        for n, row in enumerate(rows, start=2):
            where = f"requests row {n}"
            try:
                code = _text(row, "request_id")
                if not code:
                    raise ValueError("request_id is required")
                if code in seen:
                    raise ValueError(f"duplicate request_id {code} in file")
                seen.add(code)
                cust = _text(row, "customer_id")
                if cust not in known:
                    raise ValueError(f"unknown customer_id '{cust}'")
                if not _text(row, "subject") or not _text(row, "description"):
                    raise ValueError("subject and description are required")
                assignee = _text(row, "assigned_to")
                if assignee and assignee not in agents:
                    raise ValueError(f"assigned_to '{assignee}' is not an existing agent")
                status = _choice(row.get("status"), Ticket.Status, "new")
                resolution = _text(row, "resolution")
                if status in Ticket.DONE_STATUSES and not resolution:
                    raise ValueError("resolved/closed requests need a resolution")
                affected = int(_text(row, "affected_customers") or 1)
                reopen = int(_text(row, "reopen_count") or 0)
                if affected < 1 or reopen < 0:
                    raise ValueError("affected_customers must be >= 1, reopen_count >= 0")
                created_at = _datetime(row.get("created_at")) or timezone.now()
                result.append({
                    "request_code": code, "customer_code": cust,
                    "assigned_user": agents.get(assignee),
                    "notes": [x.strip() for x in _text(row, "notes").split("|") if x.strip()],
                    "file_priority": _text(row, "priority").lower(),
                    "resolved_at": _datetime(row.get("resolved_at")),
                    "values": {
                        "subject": _text(row, "subject"), "description": _text(row, "description"),
                        "category": _choice(row.get("category"), Ticket.Category, "general"),
                        "severity": _choice(row.get("severity"), Ticket.Severity, "medium"),
                        "business_impact": _choice(row.get("business_impact"), Ticket.Impact, "low"),
                        "affected_customers": affected, "status": status,
                        "sla_deadline": _datetime(row.get("sla_deadline")),
                        "resolution": resolution, "reopen_count": reopen,
                        "created_at": created_at,
                    },
                })
            except (ValueError, TypeError) as exc:
                errors.append(f"{where}: {exc}")
        return result

    # --------------------------------------------------------------- writing
    def write(self, customers, tickets, skip_existing):
        stats = {k: {"created": 0, "updated": 0, "unchanged": 0, "skipped": 0}
                 for k in ("customers", "tickets")}
        stats["tickets"]["priority_differs"] = 0

        for code, values in customers.items():
            obj, created = Customer.objects.get_or_create(customer_id=code, defaults=values)
            s = stats["customers"]
            if created:
                s["created"] += 1
            elif skip_existing:
                s["skipped"] += 1
            elif any(getattr(obj, f) != values[f] for f in CUSTOMER_FIELDS):
                for f in CUSTOMER_FIELDS:
                    setattr(obj, f, values[f])
                obj.save()
                s["updated"] += 1
            else:
                s["unchanged"] += 1

        by_code = {c.customer_id: c for c in Customer.objects.all()}
        sla_hours = get_sla_hours()
        now = timezone.now()
        s = stats["tickets"]
        for item in tickets:
            ticket = Ticket.objects.filter(request_code=item["request_code"]).first()
            created = ticket is None
            if created:
                ticket = Ticket(request_code=item["request_code"])
            elif skip_existing:
                s["skipped"] += 1
                continue

            new = dict(item["values"], customer=by_code[item["customer_code"]],
                       assigned_to=item["assigned_user"])
            if new["sla_deadline"] is None:           # keep an existing deadline
                new["sla_deadline"] = ticket.sla_deadline
            if not created and all(getattr(ticket, f) == new[f] for f in TICKET_FIELDS
                                   if new[f] is not None):
                s["unchanged"] += 1
                continue
            changed_fields = [f for f in TICKET_FIELDS
                              if created or getattr(ticket, f) != new[f]]
            for f in TICKET_FIELDS:
                setattr(ticket, f, new[f])

            # Priority is rule-based. Deadline (if not supplied) comes from the
            # priority, then the priority is recalculated with the deadline.
            apply_priority(ticket, now, include_finished=True)
            if ticket.sla_deadline is None:
                ticket.sla_deadline = deadline_for(ticket.priority, ticket.created_at, sla_hours)
                apply_priority(ticket, now, include_finished=True)
            if ticket.status in Ticket.DONE_STATUSES:
                ticket.resolved_at = item["resolved_at"] or ticket.created_at + timedelta(hours=4)
            if item["file_priority"] and item["file_priority"] != ticket.priority:
                s["priority_differs"] += 1
            ticket.save()

            log_action(None, AuditLog.Action.IMPORTED, "ticket", ticket.pk,
                       {"source": "file import", "created": created,
                        "changed_fields": changed_fields if not created else []})
            if created:
                for note in item["notes"]:
                    log_action(item["assigned_user"], AuditLog.Action.NOTE_ADDED,
                               "ticket", ticket.pk, {"text": note})
            s["created" if created else "updated"] += 1
        return stats
