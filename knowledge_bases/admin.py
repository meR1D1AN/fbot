from django.contrib import admin

from knowledge_bases.models import KnowledgeBase


@admin.register(KnowledgeBase)
class KnowledgeBaseAdmin(admin.ModelAdmin):
    """Админка для управления базой знаний."""

    list_display = ('source', 'content_preview', 'created')
    list_display_links = list_display
    list_filter = ('created',)
    search_fields = ('source', 'content')

    @admin.display(description='Превью содержания')
    def content_preview(self, obj):
        """Показывает превью содержания раздела."""
        if len(obj.content) > 100:
            return obj.content[:100] + '...'
        return obj.content
