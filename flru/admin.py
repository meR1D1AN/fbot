from django.contrib import admin, messages
from django.http import HttpResponseRedirect
from django.urls import path

from flru.models import Category, ParsingStatus, Project, SubCategory
from flru.tasks import start_periodic_parsing, stop_periodic_parsing


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'title')
    list_display_links = list_display


@admin.register(SubCategory)
class SubCategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'category')
    list_display_links = list_display


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'title',
        'link',
        'formatted_price',
        'short_description',
        'category',
        'subcategory',
        'pub_date',
        'responded',
    )
    list_display_links = list_display
    search_fields = ('title', 'description')
    list_filter = ('category', 'subcategory', 'pub_date', 'responded')

    @admin.display(description='Описание')
    def short_description(self, obj):
        if len(obj.description) > 59:
            return obj.description[:59] + '...'
        return obj.description

    @admin.display(description='Цена', ordering='price')
    def formatted_price(self, obj: Project) -> str:
        if not obj.price:
            return 'по договорённости'
        return f'{obj.price:,}'.replace(',', ' ') + ' ₽'

    def start_parsing_view(self, request):
        """Включить автоматический парсинг"""
        try:
            result = start_periodic_parsing.apply_async()
            # Ждем завершения задачи
            task_result = result.get(timeout=10)

            self.message_user(
                request,
                f'Автоматический парсинг включен. {task_result}',
                messages.SUCCESS,
            )
        except Exception as e:
            self.message_user(
                request,
                f'Ошибка при включении парсинга: {str(e)}',
                messages.ERROR,
            )
        return HttpResponseRedirect('../')

    def stop_parsing_view(self, request):
        """Остановить автоматический парсинг"""
        try:
            result = stop_periodic_parsing.apply_async()
            # Ждем завершения задачи
            task_result = result.get(timeout=10)

            self.message_user(
                request,
                f'Автоматический парсинг остановлен. {task_result}',
                messages.SUCCESS,
            )
        except Exception as e:
            self.message_user(
                request,
                f'Ошибка при остановке парсинга: {str(e)}',
                messages.ERROR,
            )
        return HttpResponseRedirect('../')

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('start-parsing/', self.admin_site.admin_view(self.start_parsing_view), name='start-parsing'),
            path('stop-parsing/', self.admin_site.admin_view(self.stop_parsing_view), name='stop-parsing'),
        ]
        return custom_urls + urls

    def changelist_view(self, request, extra_context=None):
        """Переопределяем для передачи статуса парсинга в шаблон"""
        extra_context = extra_context or {}
        extra_context['parsing_status'] = ParsingStatus.get_instance()
        return super().changelist_view(request, extra_context)


@admin.register(ParsingStatus)
class ParsingStatusAdmin(admin.ModelAdmin):
    list_display = ('id', 'is_active', 'last_run', 'next_run')
    list_display_links = list_display
    list_filter = ('last_run', 'next_run')
