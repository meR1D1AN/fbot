import logging

from django.db import models
from django.utils.translation import gettext_lazy as _

from base.models import NULLABLE, BaseModel

logger = logging.getLogger(__name__)


class KnowledgeBase(BaseModel):
    """База знаний для генерации ответов."""

    title = models.CharField(verbose_name=_('name of the knowledge base'), max_length=200)
    content = models.TextField(verbose_name=_('text of the knowledge base'))
    processed_at = models.DateTimeField(verbose_name=_('time of processing'), **NULLABLE)

    def __str__(self):
        return self.title[:50]

    class Meta:
        verbose_name = _('knowledge base')
        verbose_name_plural = _('knowledge bases')

    def save(self, *args, **kwargs):
        is_new = self._state.adding
        super().save(*args, **kwargs)

        if is_new and self.content and self.content.strip():
            from knowledge_bases.tasks import generate_chunks_and_embeddings

            generate_chunks_and_embeddings.delay(self.id)
