import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from flru.models import ParsingStatus
from flru.services.rss_pars import Parser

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
        projects_data = Parser.parse_all_projects()
        saved_count = Parser.save_projects_to_db(projects_data)

        # Обновляем статус
        now = timezone.now()
        status.last_run = now
        status.next_run = now + timedelta(minutes=30)
        status.save()

        logger.info(f'Автоматический парсинг завершен. Сохранено проектов: {saved_count}')

        return f'Парсинг завершен. Сохранено: {saved_count}'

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

        # Запускаем первую задачу немедленно
        parse_rss_periodic.apply_async(countdown=5)  # через 5 секунд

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
