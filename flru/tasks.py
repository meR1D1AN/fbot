import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from flru.models import ParsingStatus
from flru.services import DynamicParser

logger = logging.getLogger(__name__)


@shared_task
def parse_rss_periodic():
    """
    Периодическая задача для автоматического парсинга RSS.

    Запускается каждые 30 минут, если автоматический парсинг включен.
    """
    try:
        # Получаем статус парсинга
        status = ParsingStatus.get_instance()

        # Проверяем, включен ли автоматический парсинг
        if not status.is_active:
            logger.info('Автоматический парсинг отключен, пропускаем выполнение')
            return 'Парсинг отключен'

        logger.info('Запуск автоматического парсинга RSS...')

        # Выполняем парсинг
        projects_data = DynamicParser.parse_all_categories()

        # Обновляем статус
        now = timezone.now()
        status.last_run = now
        status.next_run = now + timedelta(minutes=30)
        status.save()

        if projects_data:
            summary = ', '.join(f'{title}: {count}' for title, count in projects_data.items())
        else:
            summary = 'ничего не добавлено'
        return f'Парсинг завершен. Сохранено: {summary}'

    except Exception as e:
        logger.exception(f'Ошибка при автоматическом парсинге RSS: {e}')
        return f'Ошибка: {str(e)}'


@shared_task
def start_periodic_parsing():
    """
    Задача для запуска периодического парсинга.

    Эта задача вызывается из админки при нажатии кнопки "Включить парсинг".
    """
    try:
        status = ParsingStatus.get_instance()

        if status.is_active:
            logger.warning('Периодический парсинг уже активен')
            return 'Уже активен'

        # Включаем парсинг
        status.is_active = True
        status.next_run = timezone.now() + timedelta(minutes=30)
        status.save()

        logger.info('Периодический парсинг включен')

        parse_rss_periodic.delay()

        return 'Парсинг включен'

    except Exception as e:
        logger.exception(f'Ошибка при включении периодического парсинга: {e}')
        return f'Ошибка: {str(e)}'


@shared_task
def stop_periodic_parsing():
    """
    Задача для остановки периодического парсинга.

    Эта задача вызывается из админки при нажатии кнопки "Остановить парсинг".
    """
    try:
        status = ParsingStatus.get_instance()

        if not status.is_active:
            logger.warning('Периодический парсинг уже остановлен')
            return 'Уже остановлен'

        # Выключаем парсинг
        status.is_active = False
        status.next_run = None
        status.save()

        logger.info('Периодический парсинг остановлен')

        # Для периодических задач через beat достаточно просто выключить флаг
        # revoke используется для отмены конкретных задач, но тут это не нужно

        return 'Парсинг остановлен'

    except Exception as e:
        logger.exception(f'Ошибка при остановке периодического парсинга: {e}')
        return f'Ошибка: {str(e)}'


@shared_task
def generate_project_response(project_id: int) -> str:
    """
    Генерирует ответ на проект используя базу знаний и OpenAI.

    Args:
        project_id: ID проекта для генерации ответа

    Returns:
        Статус выполнения задачи
    """
    try:
        from flru.models import Project
        from gpt.services import OpenAIService

        # Получаем проект
        project = Project.objects.get(id=project_id)

        # Инициализируем сервис OpenAI
        openai_service = OpenAIService()

        # Генерируем ответ
        generated_response, knowledge_used = openai_service.generate_response(project)

        # Сохраняем результат
        project.generated_response = generated_response

        project.save()

        logger.info(f'Успешно сгенерирован ответ для проекта "{project.title[:50]}..."')

        return f'Ответ сгенерирован. Использовано {len(knowledge_used)} разделов БЗ'

    except Project.DoesNotExist:
        error_msg = f'Проект с ID {project_id} не найден'
        logger.error(error_msg)
        return f'Ошибка: {error_msg}'

    except Exception as e:
        error_msg = f'Ошибка при генерации ответа для проекта {project_id}: {str(e)}'
        logger.exception(error_msg)
        return f'Ошибка: {error_msg}'
