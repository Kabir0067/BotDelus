import logging

from celery import shared_task

logger = logging.getLogger("botdelus.knowledge")


@shared_task(bind=True, max_retries=2, default_retry_delay=20)
def index_url_source(self, source_id: str):
    from apps.common.exceptions import AppError

    from . import knowledge
    from .models import KnowledgeSource

    source = KnowledgeSource.objects.filter(pk=source_id).first()
    if source is None:
        return
    try:
        title, text = knowledge.fetch_url(source.url)
    except (AppError, ValueError, Exception) as exc:  # noqa: BLE001 - report any fetch problem to the user
        KnowledgeSource.objects.filter(pk=source_id).update(status=KnowledgeSource.Status.FAILED,
                                                            error=str(getattr(exc, "key", exc))[:500])
        return
    if not text.strip():
        KnowledgeSource.objects.filter(pk=source_id).update(status=KnowledgeSource.Status.FAILED,
                                                            error="No readable text found")
        return
    source.content = text
    if source.title == source.url and title:
        source.title = title[:200]
    source.save(update_fields=["content", "title", "updated_at"])
    knowledge.index_source(source)


@shared_task
def reindex_source(source_id: str):
    from . import knowledge
    from .models import KnowledgeSource

    source = KnowledgeSource.objects.filter(pk=source_id).first()
    if source is not None:
        if source.kind == KnowledgeSource.Kind.URL:
            index_url_source(source_id)
        else:
            knowledge.index_source(source)
