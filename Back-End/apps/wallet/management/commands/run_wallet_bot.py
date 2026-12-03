"""Run the managers' review bot with long polling (for local development without a public HTTPS address).

    python manage.py run_wallet_bot
"""
import time

from django.core.management.base import BaseCommand, CommandError

from apps.wallet import telegram_review


class Command(BaseCommand):
    help = "Long-poll the wallet review bot (Accept / Decline buttons in the Telegram group)."

    def handle(self, *args, **options):
        if not telegram_review.configured():
            raise CommandError("Set WALLET_TELEGRAM_BOT_TOKEN and WALLET_TELEGRAM_CHAT_ID in .env")
        telegram_review.api("deleteWebhook", {"drop_pending_updates": False})
        me = telegram_review.api("getMe")
        self.stdout.write(self.style.SUCCESS(f"Review bot @{me.get('username')} is listening. Ctrl+C to stop."))
        offset = 0
        while True:
            try:
                updates = telegram_review.api("getUpdates", {"offset": offset, "timeout": 25,
                                                             "allowed_updates": ["message", "callback_query"]}, timeout=40)
            except Exception as exc:  # network hiccup — keep the bot alive
                self.stderr.write(f"getUpdates failed: {exc}")
                time.sleep(3)
                continue
            for update in updates:
                offset = update["update_id"] + 1
                try:
                    telegram_review.handle_update(update)
                except Exception as exc:
                    self.stderr.write(f"Update {update.get('update_id')} failed: {exc}")
