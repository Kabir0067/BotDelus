from django.apps import AppConfig


class CommonConfig(AppConfig):
    name = "apps.common"
    verbose_name = "Common"

    def ready(self):
        from . import schema  # noqa: F401  (registers OpenAPI extensions)
