import logging

from celery import shared_task
from django.utils import timezone

from gpt.services.llma_service import LlamaService
from knowledge_bases.models import KnowledgeBase

logger = logging.getLogger(__name__)


@shared_task(bind=True, name='gpt.generate_chunks_and_embeddings', soft_time_limit=300)
def generate_chunks_and_embeddings(self, instance_id: int) -> None:
    """
    Асинхронная задача: берёт KnowledgeBase по ID и обрабатывает через LlamaIndex.
    """
    service = LlamaService()
    logger.info(f'Задача LlamaIndex запущена для KnowledgeBase id={instance_id}')
    instance = KnowledgeBase.objects.get(id=instance_id)
    try:
        success = service.add_kb_from_model(instance)
        if success:
            logger.info('Успешно добавлен документ в индекс для KnowledgeBase %s', instance_id)
            instance.processed_at = timezone.now()
            instance.save(update_fields=['processed_at'])
        else:
            logger.warning('Не удалось добавить документ в индекс для %s', instance_id)
    except Exception as e:
        logger.exception('Ошибка LlamaService для %s: %s', instance_id, e, exc_info=True)
        raise self.retry(exc=e, countdown=60) from e
