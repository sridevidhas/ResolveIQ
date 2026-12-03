"""Write the fictional demo data to CSV files (customers + support requests).

    python manage.py generate_demo_data            # writes data/sample_*.csv
    python manage.py import_data --customers data/sample_customers.csv \\
                                 --requests data/sample_requests.csv

Why a generator instead of a fixed file? A hard-coded file would have SLA
deadlines that are all in the past a few days later. This writes timestamps
relative to *now*, so the demo always has a realistic mix of overdue,
at-risk and comfortable requests. The CSV can then be imported (and
re-imported) like any other file.
"""
import csv
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from tickets import demo_data


def iso(dt):
    return dt.replace(microsecond=0).isoformat()


class Command(BaseCommand):
    help = "Generate fictional demo CSV files with timestamps relative to now."

    def add_arguments(self, parser):
        parser.add_argument("--output-dir", default=str(Path(settings.BASE_DIR).parent / "data"))

    def handle(self, *args, **opts):
        out = Path(opts["output_dir"])
        out.mkdir(parents=True, exist_ok=True)
        now = timezone.now()

        with open(out / "sample_customers.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(demo_data.CUSTOMER_COLUMNS)
            for cid, name, company, local, phone, account, restricted in demo_data.CUSTOMERS:
                domain = company.lower().replace("&", "and").replace(" ", "")
                w.writerow([cid, name, f"{local}@{domain}.example.com", phone, company,
                            account, "yes" if restricted else "no"])

        with open(out / "sample_requests.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(demo_data.TICKET_COLUMNS)
            for i, t in enumerate(demo_data.TICKETS, start=1):
                (cust, cat, sev, impact, affected, subject, desc, status, agent,
                 age_h, due_h, resolution, reopen, notes) = t
                created = now - timedelta(hours=age_h)
                resolved_at = ""
                if status in ("resolved", "closed"):
                    resolved_at = iso(max(created + timedelta(hours=2), now - timedelta(hours=1))
                                      if age_h < 6 else created + timedelta(hours=min(age_h - 1, 20)))
                w.writerow([f"REQ-{1000 + i}", cust, subject, desc, cat, sev, impact, affected,
                            "", f"agent_{agent}" if agent else "", status,
                            iso(now + timedelta(hours=due_h)), iso(created), resolution,
                            resolved_at, reopen, notes])

        self.stdout.write(self.style.SUCCESS(
            f"Wrote {len(demo_data.CUSTOMERS)} customers and {len(demo_data.TICKETS)} requests to {out}"))
