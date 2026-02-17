import logging

from django.db import models

from base.models import NULLABLE, BaseModel

logger = logging.getLogger(__name__)


class KnowledgeBase(BaseModel):
    """База знаний для генерации ответов."""

    source = models.CharField(verbose_name='Название раздела', max_length=200)
    content = models.TextField(verbose_name='Текст')
    processed_at = models.DateTimeField(verbose_name='Время обработки', **NULLABLE)

    class Meta:
        verbose_name = 'База знаний'
        verbose_name_plural = 'Базы знаний'

    def __str__(self):
        return self.source[:50]

    def save(self, *args, **kwargs):
        is_new = self._state.adding
        super().save(*args, **kwargs)

        if is_new and self.content and self.content.strip():
            # Автоматически запускаем обработку для новых записей
            from knowledge_bases.tasks import generate_chunks_and_embeddings

            generate_chunks_and_embeddings.delay(self.id)
