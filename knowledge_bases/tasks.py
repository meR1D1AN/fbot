import logging

from celery import shared_task
from django.utils import timezone

from knowledge_bases.models import KnowledgeBase
from knowledge_bases.services.llma_service import LlamaService

logger = logging.getLogger(__name__)


@shared_task(bind=True, name='knowledge_bases.generate_chunks_and_embeddings', soft_time_limit=300)
def generate_chunks_and_embeddings(self, instance_id: int):
    """
    Асинхронная задача: берёт KnowledgeBase по ID и обрабатывает через LlamaIndex.
    """
    logger.info(f'Задача LlamaIndex запущена для KnowledgeBase id={instance_id}')

    try:
        instance = KnowledgeBase.objects.get(id=instance_id)
    except KnowledgeBase.DoesNotExist:
        logger.warning(f'Запись {instance_id} удалена → пропуск')
        return

    if not instance.content.strip():
        logger.warning(f'Пустой content для {instance_id} → пропуск')
        return

    service = LlamaService()

    try:
        # Используем новый метод добавления в индекс
        success = service.add_kb_from_model(instance)

        if success:
            logger.info('Успешно добавлен документ в индекс для KnowledgeBase %s', instance_id)
            # Помечаем, что обработано (опционально)
            instance.processed_at = timezone.now()
            instance.save(update_fields=['processed_at'])
        else:
            logger.warning('Не удалось добавить документ в индекс для %s', instance_id)

    except Exception as e:
        logger.exception('Ошибка LlamaService для %s: %s', instance_id, e, exc_info=True)
        raise self.retry(exc=e, countdown=60) from e
