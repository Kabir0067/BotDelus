from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _seed(sender, **kwargs):
    from .plans import seed_plans

    seed_plans()


class BillingConfig(AppConfig):
    name = "apps.billing"
    verbose_name = "Billing"

    def ready(self):
        post_migrate.connect(_seed, sender=self, dispatch_uid="botdelus.billing.seed")
