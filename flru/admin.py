import logging

from django.contrib import admin, messages
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from flru.models import Category, ParsingStatus, Project
from flru.services.fl_description_parser import get_full_description, is_description_truncated
from flru.tasks import start_periodic_parsing, stop_periodic_parsing
from gpt.services.llma_service import LlamaService

logger = logging.getLogger(__name__)


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'title',
        'display_link',
        'formatted_price',
        'short_description',
        'categories',
        'pub_date',
        'responded',
    )
    list_display_links = list_display
    search_fields = ('title', 'description', 'category')
    list_filter = ('category', 'pub_date', 'responded')

    @admin.display(description=_('links'))
    def display_link(self, obj: Project) -> str:
        return format_html('<a href="{}" target="_blank" rel="noreferrer">перейти на fl.ru</a>', obj.link)

    @admin.display(description=_('categories'))
    def categories(self, obj: Project) -> str:
        if not obj.category:
            return '-'
        parts = [obj.category.category_title or '']
        if obj.category.subcategory_title:
            parts.append(obj.category.subcategory_title)
        return format_html('<span>{}</span>', format_html(' -><br>'.join(parts)))

    @admin.display(description=_('descriptions'))
    def short_description(self, obj: Project):
        if len(obj.description) > 59:
            return obj.description[:59] + '...'
        return obj.description

    @admin.display(description=_('price'), ordering='price')
    def formatted_price(self, obj: Project) -> str:
        if not obj.price:
            return 'по договорённости'
        return f'{obj.price:,}'.replace(',', ' ') + ' ₽'

    def start_parsing_view(self, request) -> HttpResponseRedirect:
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

    def get_urls(self) -> list:
        urls = super().get_urls()
        custom_urls = [
            path(
                '<int:project_id>/generate-response/',
                self.admin_site.admin_view(self.generate_response_view),
                name='generate-response',
            ),
            path('start-parsing/', self.admin_site.admin_view(self.start_parsing_view), name='start-parsing'),
            path('stop-parsing/', self.admin_site.admin_view(self.stop_parsing_view), name='stop-parsing'),
        ]
        return custom_urls + urls

    def changelist_view(self, request, extra_context=None):
        """Переопределяем для передачи статуса парсинга в шаблон"""
        extra_context = extra_context or {}
        extra_context['parsing_status'] = ParsingStatus.get_instance()
        return super().changelist_view(request, extra_context)

    def generate_response_view(self, request, project_id) -> JsonResponse | HttpResponseRedirect:
        """Генерирует ответ от GPT для проекта"""
        project = get_object_or_404(Project, pk=project_id)

        try:
            if is_description_truncated(project.description):
                logger.info(f'Описание проекта {project_id} обрезано, получаем полное описание')
                full_description = get_full_description(project.link)

                if full_description and full_description != project.description:
                    project.description = full_description
                    project.save(update_fields=['description'])
                    logger.info(f'Полное описание сохранено для проекта {project_id}')

            service = LlamaService()
            generated_response = service.generate_answer(
                project_title=project.title, project_description=project.description, project_price=project.price
            )

            # Сохраняем сгенерированный ответ
            project.generated_response = generated_response
            project.save()

            used_sources = 'база знаний LlamaIndex'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                # AJAX запрос - возвращаем JSON
                return JsonResponse(
                    {
                        'success': True,
                        'message': f'Ответ успешно сгенерирован для проекта "{project.title[:50]}..."',
                        'sources': used_sources,
                    }
                )
            else:
                # Обычный запрос - показываем сообщение и редиректим
                self.message_user(
                    request,
                    (
                        f'Ответ успешно сгенерирован для проекта "{project.title[:50]}...". '
                        f'Использованные разделы: {used_sources}'
                    ),
                    messages.SUCCESS,
                )
                return HttpResponseRedirect(reverse('admin:flru_project_change', args=[project_id]))

        except Exception as e:
            logger.error(f'Ошибка при генерации ответа для проекта {project_id}: {str(e)}', exc_info=True)
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                # AJAX запрос - возвращаем JSON с ошибкой
                return JsonResponse({'success': False, 'message': f'Ошибка при генерации ответа: {str(e)}'})
            else:
                # Обычный запрос - показываем сообщение и редиректим
                self.message_user(
                    request,
                    f'Ошибка при генерации ответа: {str(e)}',
                    messages.ERROR,
                )
                return HttpResponseRedirect(reverse('admin:flru_project_change', args=[project_id]))


@admin.register(ParsingStatus)
class ParsingStatusAdmin(admin.ModelAdmin):
    list_display = ('id', 'is_active', 'last_run', 'next_run')
    list_display_links = list_display
    list_filter = ('last_run', 'next_run')


@admin.register(Category)
class NewCategoryAdmin(admin.ModelAdmin):
    list_display = ('category_id', 'category_title', 'subcategory_id', 'subcategory_title', 'link')
    list_display_links = list_display
