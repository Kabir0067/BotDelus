from celery import shared_task


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_email_task(self, log_id, to_email, subject, html, text):
    from .services import _send_now

    try:
        _send_now(log_id, to_email, subject, html, text)
    except Exception as exc:  # pragma: no cover - network dependent
        raise self.retry(exc=exc)
