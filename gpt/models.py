from django.db import models
from django.utils.translation import gettext_lazy as _

from base.models import NULLABLE, BaseModel
from gpt.choices import EmbeddingModelChoices, TextModelChoices


class TextModel(BaseModel):
    """Модели GPT."""

    model_title = models.CharField(
        verbose_name=_('model selection'),
        choices=TextModelChoices.choices,
        default=TextModelChoices.GPT_5_MINI,
        max_length=100,
        unique=True,
    )
    input = models.DecimalField(
        verbose_name=_('cost per 1M inputs tokens'), max_digits=10, decimal_places=2, **NULLABLE
    )
    cached_input = models.DecimalField(
        verbose_name=_('cost per 1M cached inputs tokens'), max_digits=10, decimal_places=3, **NULLABLE
    )
    output = models.DecimalField(
        verbose_name=_('cost per 1M outputs tokens'), max_digits=10, decimal_places=2, **NULLABLE
    )

    def __str__(self):
        return self.model_title

    class Meta:
        verbose_name = _('text model')
        verbose_name_plural = _('text models')

    def save(self, *args, **kwargs):
        is_new = self._state.adding
        super().save(*args, **kwargs)

        if is_new or not self.input:
            from gpt.tasks import update_text_model_prices

            update_text_model_prices.delay(self.id)


class EmbeddingModel(BaseModel):
    """Embedding GPT."""

    model_title = models.CharField(
        verbose_name=_('model selection'),
        choices=EmbeddingModelChoices.choices,
        default=EmbeddingModelChoices.TEXT_EMBEDDING_3_SMALL,
        max_length=100,
        unique=True,
    )
    cost = models.DecimalField(
        verbose_name=_('cost per 1M inputs tokens'), max_digits=10, decimal_places=2, **NULLABLE
    )

    def __str__(self):
        return self.model_title

    class Meta:
        verbose_name = _('embedding model')
        verbose_name_plural = _('embedding models')

    def save(self, *args, **kwargs):
        is_new = self._state.adding
        super().save(*args, **kwargs)

        if is_new or not self.cost:
            from gpt.tasks import update_embedding_model_prices

            update_embedding_model_prices.delay(self.id)


class UsedGPT(BaseModel):
    """Использованная модель для ответов и для embeddings."""

    answer_gpt = models.ForeignKey(
        TextModel, on_delete=models.CASCADE, related_name='answer', verbose_name=_('answer GPT')
    )
    embeddings_gpt = models.ForeignKey(
        EmbeddingModel, on_delete=models.CASCADE, related_name='embeddings', verbose_name=_('embeddings GPT')
    )
    system_prompt = models.TextField(verbose_name=_('system prompt'))

    def __str__(self):
        return f'Answer GPT: {self.answer_gpt.model_title} Embeddings GPT: {self.embeddings_gpt.model_title}'

    class Meta:
        verbose_name = _('used GPT')
        verbose_name_plural = _('used GPTs')

    def save(self, *args, **kwargs):
        self.__class__.objects.exclude(id=self.pk).delete()
        super().save(*args, **kwargs)
