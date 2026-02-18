from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from knowledge_bases.models import KnowledgeBase


@admin.register(KnowledgeBase)
class KnowledgeBaseAdmin(admin.ModelAdmin):
    """Админка для управления базой знаний."""

    list_display = ('title', 'content_preview', 'created', 'processed_at')
    list_display_links = list_display
    list_filter = ('created', 'processed_at')
    search_fields = ('title', 'content')

    @admin.display(description=_('Preview of the content'))
    def content_preview(self, obj: KnowledgeBase) -> str:
        """Показывает превью содержания раздела."""
        if len(obj.content) > 100:
            return obj.content[:100] + '...'
        return obj.content
