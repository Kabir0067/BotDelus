"""Point the review bot's webhook at this server (production, needs a public HTTPS BACKEND/TELEGRAM_WEBHOOK_BASE_URL)."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.wallet import telegram_review


class Command(BaseCommand):
    help = "Register the wallet review bot webhook."

    def handle(self, *args, **options):
        if not telegram_review.configured():
            raise CommandError("Set WALLET_TELEGRAM_BOT_TOKEN and WALLET_TELEGRAM_CHAT_ID in .env")
        base = settings.TELEGRAM_WEBHOOK_BASE_URL
        if not base.startswith("https://"):
            raise CommandError("Telegram needs HTTPS. Use `python manage.py run_wallet_bot` locally instead.")
        url = f"{base}/webhooks/wallet-telegram/{telegram_review.webhook_secret()}/"
        telegram_review.api("setWebhook", {"url": url, "secret_token": telegram_review.webhook_secret(),
                                           "allowed_updates": ["message", "callback_query"]})
        self.stdout.write(self.style.SUCCESS("Webhook set. Add the bot to the group and make it an admin."))
