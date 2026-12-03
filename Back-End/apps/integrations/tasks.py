from celery import shared_task


@shared_task(bind=True, max_retries=4)
def deliver_event(self, integration_id: str, event: str, payload: dict):
    from .models import Integration, IntegrationDelivery
    from .services import deliver

    integration = Integration.objects.filter(pk=integration_id, is_active=True).first()
    if integration is None:
        return
    result = deliver(integration, event, payload, attempt=self.request.retries + 1)
    retryable = result.response_code is None or result.response_code >= 500 or result.response_code == 429
    if result.status == IntegrationDelivery.Status.FAILED and retryable and not self.request.is_eager:
        raise self.retry(countdown=30 * (2 ** self.request.retries))
