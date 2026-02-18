from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from gpt.models import EmbeddingModel, TextModel, UsedGPT


@admin.register(TextModel)
class TextModelAdmin(admin.ModelAdmin):
    """Админка для выбора текстовых моделей GPT."""

    list_display = ('id', 'model_title', 'input', 'cached_input', 'output')
    list_display_links = list_display


@admin.register(EmbeddingModel)
class EmbeddingModelAdmin(admin.ModelAdmin):
    """Админка для выбора embeddings моделей GPT."""

    list_display = ('id', 'model_title', 'cost')
    list_display_links = list_display


@admin.register(UsedGPT)
class UsedGptAdmin(admin.ModelAdmin):
    """Админка для выбора моделей внутри проекта."""

    list_display = ('id', 'answer_gpt', 'embeddings_gpt', 'short_prompt')
    list_display_links = list_display

    def has_add_permission(self, request):
        return not UsedGPT.objects.exists()

    @admin.display(description=_('system prompts'))
    def short_prompt(self, obj: UsedGPT):
        if len(obj.system_prompt) > 59:
            return obj.system_prompt[:59] + '...'
        return obj.system_prompt
