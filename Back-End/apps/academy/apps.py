from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _seed(sender, **kwargs):
    from .content import seed_academy

    seed_academy()


class AcademyConfig(AppConfig):
    name = "apps.academy"
    verbose_name = "Academy"

    def ready(self):
        post_migrate.connect(_seed, sender=self, dispatch_uid="botdelus.academy.seed")
