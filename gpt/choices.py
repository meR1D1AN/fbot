from django.utils.translation import gettext_lazy as _

from base.choices import BaseTextChoice


class TextModelChoices(BaseTextChoice):
    GPT_5_1 = 'gpt-5.1', _('gpt-5.1')
    GPT_5_MINI = 'gpt-5-mini', _('gpt-5-mini')
    GPT_4_1 = 'gpt-4.1', _('gpt-4.1')
    GPT_4_1_MINI = 'gpt-4.1-mini', _('gpt-4.1-mini')


class EmbeddingModelChoices(BaseTextChoice):
    TEXT_EMBEDDING_3_SMALL = 'text-embedding-3-small', _('text-embedding-3-small')
    TEXT_EMBEDDING_3_LARGE = 'text-embedding-3-large', _('text-embedding-3-large')
    TEXT_EMBEDDING_3_ADA = 'text-embedding-ada-002', _('text-embedding-ada-002')
