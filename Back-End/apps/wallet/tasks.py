from celery import shared_task


@shared_task(bind=True, max_retries=2, default_retry_delay=30)
def process_topup_task(self, topup_id: str):
    from .services import process_topup

    process_topup(topup_id)
