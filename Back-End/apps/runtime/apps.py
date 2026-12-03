from django.apps import AppConfig


def _allow_public_cors(sender, request, **kwargs):
    """The website widget is embedded on customers' domains: allow any origin for public endpoints."""
    return request.path.startswith("/api/v1/public/")


class RuntimeConfig(AppConfig):
    name = "apps.runtime"
    verbose_name = "Runtime (conversations)"

    def ready(self):
        from corsheaders.signals import check_request_enabled

        check_request_enabled.connect(_allow_public_cors, dispatch_uid="botdelus.public_cors")
