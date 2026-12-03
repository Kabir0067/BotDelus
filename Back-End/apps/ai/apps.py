from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _seed(sender, **kwargs):
    from .catalog import seed_models

    seed_models()


class AIConfig(AppConfig):
    name = "apps.ai"
    verbose_name = "AI"

    def ready(self):
        post_migrate.connect(_seed, sender=self, dispatch_uid="botdelus.ai.seed")
