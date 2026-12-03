"""Run the BotDelus scheduler without Celery Beat (local development, small servers).

    python manage.py run_scheduler          # every 60 s until Ctrl+C
    python manage.py run_scheduler --once   # a single pass
"""
import time

from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Send due auto-funnel steps and start scheduled broadcasts"

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")
        parser.add_argument("--interval", type=int, default=60)

    def handle(self, *args, **options):
        from apps.runtime.tasks import run_scheduler

        while True:
            result = run_scheduler()
            self.stdout.write(f"{time.strftime('%H:%M:%S')} {result}")
            if options["once"]:
                return
            time.sleep(max(10, options["interval"]))
