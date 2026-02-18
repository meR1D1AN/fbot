import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from flru.models import Category, ParsingStatus
from flru.services.rss_parser import DynamicParser

logger = logging.getLogger(__name__)


@shared_task
def parse_rss_periodic():
    """
    Периодическая задача для автоматического парсинга RSS.
    Запускается каждые 30 минут, если автоматический парсинг включен.
    """
    try:
        status = ParsingStatus.get_instance()

        if not status.is_active:
            logger.info('Автоматический парсинг отключен, пропускаем выполнение')
            return 'Парсинг отключен'
        logger.info('Запуск автоматического парсинга RSS...')
        projects_data = DynamicParser.parse_all_categories()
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
        status.is_active = False
        status.next_run = None
        status.save()
        logger.info('Периодический парсинг остановлен')
        return 'Парсинг остановлен'

    except Exception as e:
        logger.exception(f'Ошибка при остановке периодического парсинга: {e}')
        return f'Ошибка: {str(e)}'


@shared_task
def parse_category_and_projects(category_id: int):
    """
    Задача для парсинга информации о категории и связанных проектов.
    Запускается после сохранения Category модели.
    """
    try:
        category = Category.objects.get(id=category_id)

        if not category.link:
            logger.info(f'Категория {category_id} не имеет ссылки для парсинга')
            return 'Нет ссылки для парсинга'
        logger.info(f'Парсинг категории {category_id} по ссылке: {category.link}')
        info = DynamicParser.parse_category(category.link)
        logger.info(
            f'Получена информация о категории: '
            f'category_id={info.category_id}, '
            f'category_title={info.category_title}, '
            f'subcategory_id={info.subcategory_id}, '
            f'subcategory_title={info.subcategory_title}'
        )

        updated_fields = []

        for field, value in info.__dict__.items():
            if value is not None and getattr(category, field) != value:
                old_value = getattr(category, field)
                setattr(category, field, value)
                updated_fields.append(field)
                logger.info(f'Поле {field}: {old_value} -> {value}')

        if updated_fields:
            category.save(update_fields=updated_fields)
            logger.info(f'Обновлены поля категории {category_id}: {", ".join(updated_fields)}')
        else:
            logger.info(f'Нет полей для обновления категории {category_id}')

        projects_count = DynamicParser._parse_link(category)
        logger.info(f'Для категории {category_id} добавлено {projects_count} проектов')
        return f'Категория обновлена, добавлено {projects_count} проектов'

    except Category.DoesNotExist:
        logger.error(f'Категория с id {category_id} не найдена')
        return f'Категория {category_id} не найдена'
    except Exception as e:
        logger.exception(f'Ошибка при парсинге категории {category_id}: {e}')
        return f'Ошибка: {str(e)}'
