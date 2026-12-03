"""Fill an account with realistic sample data for a presentation.

    python manage.py seed_demo --email you@company.com --language ru
"""
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.demo import seed_workspace
from apps.accounts.models import User
from apps.workspaces.services import ensure_personal_workspace


class Command(BaseCommand):
    help = "Create 3 published demo bots with a month of chats, leads, orders and analytics in a user's workspace."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--language", choices=["ru", "en"], default="ru")
        parser.add_argument("--days", type=int, default=30)

    def handle(self, *args, **options):
        user = User.objects.filter(email__iexact=options["email"]).first()
        if user is None:
            raise CommandError(f"User {options['email']} not found — register first.")
        workspace = ensure_personal_workspace(user)
        bots = seed_workspace(workspace, user, options["language"], days=options["days"])
        self.stdout.write(self.style.SUCCESS(f"Demo data ready: {len(bots)} bots created in workspace {workspace.pk}"))
