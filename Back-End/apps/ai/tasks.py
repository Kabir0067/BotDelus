from celery import shared_task


@shared_task
def sync_models():
    from .catalog import sync_all

    return sync_all()
