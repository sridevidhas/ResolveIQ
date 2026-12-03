"""Create the fictional demo accounts (safe to run repeatedly).

    python manage.py seed_users
    python manage.py seed_users --password "Another-Demo-Pass-1" --reset-passwords

Existing users are left untouched unless --reset-passwords is given.
These are DEMO accounts with a shared demo password - never use this command
or this password on a real system.
"""
from django.core.management.base import BaseCommand

from accounts.models import User

DEMO_USERS = [
    ("admin_demo", "Alex", "Morgan", "admin"),
    ("mgr_priya", "Priya", "Nair", "manager"),
    ("mgr_daniel", "Daniel", "Okafor", "manager"),
    ("agent_aisha", "Aisha", "Khan", "agent"),
    ("agent_ben", "Ben", "Turner", "agent"),
    ("agent_carlos", "Carlos", "Mendes", "agent"),
    ("agent_dana", "Dana", "Whitfield", "agent"),
    ("agent_ethan", "Ethan", "Park", "agent"),
]
DEFAULT_PASSWORD = "ResolveIQ-demo-1"


class Command(BaseCommand):
    help = "Create demo admin, manager and agent users."

    def add_arguments(self, parser):
        parser.add_argument("--password", default=DEFAULT_PASSWORD)
        parser.add_argument("--reset-passwords", action="store_true",
                            help="Also reset the password of users that already exist.")

    def handle(self, *args, **opts):
        created = updated = 0
        for username, first, last, role in DEMO_USERS:
            user, was_created = User.objects.get_or_create(
                username=username,
                defaults={"first_name": first, "last_name": last, "role": role,
                          "email": f"{username}@example.com",
                          "is_staff": role == "admin"},
            )
            if was_created or opts["reset_passwords"]:
                user.set_password(opts["password"])
                user.save()
            created += was_created
            updated += (not was_created and opts["reset_passwords"])
            self.stdout.write(f"  {'created' if was_created else 'exists '}  {username:<14} {role}")
        self.stdout.write(self.style.SUCCESS(
            f"Users: {created} created, {len(DEMO_USERS) - created} already existed"
            f"{f', {updated} passwords reset' if updated else ''}."))
        if created or opts["reset_passwords"]:
            self.stdout.write(f"Demo password for new/reset users: {opts['password']}")
