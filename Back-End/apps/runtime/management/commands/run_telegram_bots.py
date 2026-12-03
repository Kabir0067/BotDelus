"""Long-poll active user Telegram bots locally when no public HTTPS webhook URL is set.

    python manage.py run_telegram_bots
    python manage.py run_telegram_bots --once
"""
from __future__ import annotations

import threading
import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, close_old_connections, transaction

from apps.bots.models import Bot
from apps.bots.telegram import TelegramClient, TelegramError
from apps.runtime.channels import process_telegram_update
from apps.runtime.models import ProcessedUpdate


def poll_bot_once(bot: Bot, offset: int = 0, timeout: int = 20) -> int:
    """Fetch pending Telegram updates for one bot, deduplicate, and run them through the runtime engine."""
    token = bot.get_telegram_token()
    if not token:
        return offset
    client = TelegramClient(token)
    updates = client.get_updates(offset=offset, timeout=timeout)
    for update in updates:
        update_id = update.get("update_id")
        if update_id is not None:
            offset = max(offset, int(update_id) + 1)
            try:
                with transaction.atomic():
                    ProcessedUpdate.objects.create(bot_id=bot.pk, update_id=int(update_id))
            except IntegrityError:
                continue
        process_telegram_update(str(bot.pk), update)
    return offset


class Command(BaseCommand):
    help = "Long-poll active Telegram bots locally (for development without a public HTTPS webhook URL)."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Poll each active bot once and exit.")
        parser.add_argument("--timeout", type=int, default=20, help="Long-poll timeout in seconds.")
        parser.add_argument("--bot", type=str, default="", help="Optional Bot UUID to poll.")
        parser.add_argument("--force", action="store_true", help="Run even if TELEGRAM_WEBHOOK_BASE_URL is HTTPS.")

    def _active_bots(self, bot_id: str) -> list[Bot]:
        qs = Bot.objects.alive().filter(
            status=Bot.Status.ACTIVE,
            published_version__isnull=False,
            telegram_bot_id__isnull=False,
        )
        if bot_id:
            qs = qs.filter(pk=bot_id)
        return [b for b in qs if b.telegram_token_encrypted]

    def _prepare_bot(self, bot: Bot):
        token = bot.get_telegram_token()
        if not token:
            return
        client = TelegramClient(token)
        try:
            client.delete_webhook()
            from apps.bots.telegram_profile import sync as sync_profile

            sync_profile(bot)
        except TelegramError as exc:
            self.stderr.write(f"@{bot.telegram_username or bot.pk}: prepare failed: {exc}")

    def handle(self, *args, **options):
        if settings.TELEGRAM_WEBHOOK_BASE_URL.startswith("https://") and not options["force"]:
            raise CommandError(
                "TELEGRAM_WEBHOOK_BASE_URL is already HTTPS (webhooks are active). Pass --force to override."
            )
        timeout = max(1, min(50, options["timeout"]))
        bot_filter = (options["bot"] or "").strip()

        if options["once"]:
            bots = self._active_bots(bot_filter)
            if not bots:
                self.stdout.write("No active published Telegram bots found.")
                return
            for bot in bots:
                self._prepare_bot(bot)
                poll_bot_once(bot, offset=0, timeout=0)
                self.stdout.write(self.style.SUCCESS(f"Polled @{bot.telegram_username or bot.pk}"))
            return

        self.stdout.write(self.style.SUCCESS("BotDelus Telegram local poller started. Ctrl+C to stop."))
        workers: dict[str, threading.Thread] = {}
        stop_flags: dict[str, threading.Event] = {}

        def worker(bot_id: str, stop: threading.Event):
            offset = 0
            prepared = False
            while not stop.is_set():
                try:
                    bot = Bot.objects.alive().filter(pk=bot_id).first()
                    if (
                        bot is None
                        or bot.status != Bot.Status.ACTIVE
                        or not bot.published_version_id
                        or not bot.telegram_connected
                    ):
                        break
                    if not prepared:
                        self._prepare_bot(bot)
                        prepared = True
                        self.stdout.write(self.style.SUCCESS(f"Listening @{bot.telegram_username or bot.pk}"))
                    offset = poll_bot_once(bot, offset=offset, timeout=timeout)
                except TelegramError as exc:
                    self.stderr.write(f"Bot {bot_id} Telegram error: {exc}")
                    time.sleep(exc.retry_after or 3)
                except Exception as exc:
                    self.stderr.write(f"Bot {bot_id} error: {exc}")
                    time.sleep(3)
                finally:
                    close_old_connections()

        try:
            while True:
                active = {str(b.pk): b for b in self._active_bots(bot_filter)}
                for bid, stop in list(stop_flags.items()):
                    if bid not in active or not workers[bid].is_alive():
                        stop.set()
                        workers.pop(bid, None)
                        stop_flags.pop(bid, None)
                for bid in active:
                    if bid not in workers:
                        ev = threading.Event()
                        th = threading.Thread(target=worker, args=(bid, ev), daemon=True, name=f"tg-poll-{bid[:8]}")
                        stop_flags[bid] = ev
                        workers[bid] = th
                        th.start()
                time.sleep(5)
        except KeyboardInterrupt:
            for ev in stop_flags.values():
                ev.set()
            self.stdout.write("Stopped.")
