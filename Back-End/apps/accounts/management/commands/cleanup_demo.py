from django.core.management.base import BaseCommand

from apps.accounts.demo import cleanup_expired


class Command(BaseCommand):
    help = "Delete one-click demo accounts older than DEMO_TTL_HOURS."

    def handle(self, *args, **options):
        total = 0
        while True:
            removed = cleanup_expired(limit=200)
            total += removed
            if removed < 200:
                break
        self.stdout.write(self.style.SUCCESS(f"Removed {total} expired demo accounts"))
