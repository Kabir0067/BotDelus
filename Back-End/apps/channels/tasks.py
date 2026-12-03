from celery import shared_task


@shared_task(bind=True, max_retries=3, default_retry_delay=5)
def process_meta_event(self, connection_id: str, payload: dict):
    from .services import process_event

    try:
        process_event(connection_id, payload)
    except Exception as exc:  # pragma: no cover
        if self.request.called_directly or self.request.is_eager:
            raise
        raise self.retry(exc=exc)
