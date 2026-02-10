import logging
import re
import time
from datetime import datetime
from typing import Any
from urllib.parse import parse_qs, urlparse

import feedparser
from django.db import transaction
from django.utils import timezone

from flru.models import Category, Project, SubCategory

logger = logging.getLogger(__name__)


class Parser:
    CATEGORIES = {
        # Сайты (category=2)
        'web_programming': 'https://www.fl.ru/rss/all.xml?category=2&subcategory=9',  # Веб-программирование
        'turnkey_website': 'https://www.fl.ru/rss/all.xml?category=2&subcategory=27',  # Сайт «под ключ»
        'cms_system': 'https://www.fl.ru/rss/all.xml?category=2&subcategory=86',  # CMS (системы управления)
        'online_store': 'https://www.fl.ru/rss/all.xml?category=2&subcategory=217',  # Интернет-магазин
        # Программирование (category=5)
        'web_prog': 'https://www.fl.ru/rss/all.xml?category=5&subcategory=37',  # Веб-программирование
        'crm_erp': 'https://www.fl.ru/rss/all.xml?category=5&subcategory=222',  # Разработка CRM и ERP
        'chat_bots': 'https://www.fl.ru/rss/all.xml?category=5&subcategory=279',  # Разработка Чат-ботов
        'create_mvp': 'https://www.fl.ru/rss/all.xml?category=5&subcategory=589',  # Создание MVP
        'fullstack': 'https://www.fl.ru/rss/all.xml?category=5&subcategory=741',  # Fullstack
        'devops': 'https://www.fl.ru/rss/all.xml?category=5&subcategory=775',  # DevOps
        # Аутсорсинг и консалтинг (category=13)
        'qa': 'https://www.fl.ru/rss/all.xml?category=13&subcategory=82',  # QA (тестирование)
        'programmings': 'https://www.fl.ru/rss/all.xml?category=13&subcategory=124',  # Программирование
        # Автоматизация бизнеса (category=41)
        'erp_system': 'https://www.fl.ru/rss/all.xml?category=41&subcategory=176',  # ERP-системы
        'logistics': 'https://www.fl.ru/rss/all.xml?category=41&subcategory=488',  # Логистика
        'medical_institutions': 'https://www.fl.ru/rss/all.xml?category=41&subcategory=489',  # Медицинские учреждения
        'trading_enterprises': 'https://www.fl.ru/rss/all.xml?category=41&subcategory=490',  # Предприятия торговли
        'warehouse_accounting': 'https://www.fl.ru/rss/all.xml?category=41&subcategory=499',  # Складской учет
        'sales': 'https://www.fl.ru/rss/all.xml?category=41&subcategory=626',  # Продажи
        'mailing_automation': 'https://www.fl.ru/rss/all.xml?category=41&subcategory=628',  # Автоматизация рассылок
        'bots_business': 'https://www.fl.ru/rss/all.xml?category=41&subcategory=629',  # Боты для бизнеса
    }

    @staticmethod
    def parse_rss_feed(url: str) -> dict[str, Any]:
        try:
            feed = feedparser.parse(url)
            updated_parsed = feed.get('feed', {}).get('updated_parsed')
            if updated_parsed:
                last_updated = timezone.make_aware(datetime.fromtimestamp(time.mktime(updated_parsed)))
            else:
                last_updated = timezone.now()

            projects = []
            for entry in feed.entries:
                try:
                    raw_title = entry.get('title', '')
                    title = re.sub(r'\s*\(Б[^)]+\)', '', raw_title).strip()
                    budget_match = re.search(r'\(Бюджет:\s*([0-9\s]+)[^)]*\)', raw_title)

                    if budget_match:
                        price_str = budget_match.group(1).replace(' ', '')
                        price = int(price_str) if price_str.isdigit() else None
                    else:
                        price = None

                    link = entry.get('link', '')
                    category_full = entry.get('tags', [{}])[0].get('term', 'Пусто') if entry.get('tags') else 'Пусто'

                    category, subcategory = category_full.split(' / ', 1)
                    category = category.strip()
                    subcategory = subcategory.strip()

                    description = entry.get('summary', '')
                    published_parsed = entry.get('published_parsed')
                    publish_date = timezone.make_aware(datetime.fromtimestamp(time.mktime(published_parsed)))

                    project_data = {
                        'publish_date': publish_date,
                        'category': category,
                        'subcategory': subcategory,
                        'title': title,
                        'price': price,
                        'link': link,
                        'description': description,
                    }
                    projects.append(project_data)

                except (KeyError, IndexError, ValueError, TypeError) as e:
                    logger.warning(f'Пропущена запись из-за ошибки: {e}')
                    continue

            return {'last_updated': last_updated, 'projects': projects if projects else 'Ни одного проекта нет'}

        except Exception as e:
            return {'last_updated': timezone.now(), 'projects': f'Ошибка при парсинге RSS: {str(e)}'}

    @classmethod
    def parse_all_projects(cls) -> dict[str, Any]:
        all_projects = []
        latest_update = None

        for category_name, url in cls.CATEGORIES.items():
            try:
                result = cls.parse_rss_feed(url)

                if latest_update is None or result['last_updated'] > latest_update:
                    latest_update = result['last_updated']

                if isinstance(result['projects'], list):
                    category_id, subcategory_id = Parser.extract_ids_from_url(url)
                    for project in result['projects']:
                        project['category_id'] = category_id
                        project['subcategory_id'] = subcategory_id
                        project['category_last_updated'] = result['last_updated']
                        all_projects.append(project)

                logger.info(
                    f'Обработана категория: {category_name}\n'
                    f'{len(result["projects"]) if isinstance(result["projects"], list) else 0} проектов'
                )
            except Exception as e:
                logger.exception(f'Ошибка при парсинге категории {category_name}: {e}')
                continue

        return {
            'last_updated': latest_update if latest_update else timezone.now(),
            'projects': all_projects if all_projects else 'Ни одного проекта нет',
        }

    @classmethod
    def get_available_categories(cls) -> list[str]:
        """Возвращает список всех доступных категорий."""
        return list(cls.CATEGORIES.keys())

    @staticmethod
    def extract_ids_from_url(url: str) -> tuple[int, int]:
        parsed_url = urlparse(url)
        query_params = parse_qs(parsed_url.query)
        category_id = int(query_params.get('category', [0])[0])
        subcategory_id = int(query_params.get('subcategory', [0])[0])
        return category_id, subcategory_id

    @staticmethod
    def save_projects_to_db(projects_data: dict[str, Any]) -> int:
        if not isinstance(projects_data.get('projects'), list):
            logger.warning('Нет проектов для сохранения')
            return 0

        saved_count = 0

        for project_data in projects_data['projects']:
            try:
                with transaction.atomic():
                    category_id = project_data.get('category_id')
                    subcategory_id = project_data.get('subcategory_id')
                    if not category_id or not subcategory_id:
                        logger.warning(
                            f'Пропущен проект без id category subcategory: {project_data.get("title", "Без названия")}'
                        )
                        continue

                    category, category_created = Category.objects.get_or_create(
                        id=category_id, defaults={'title': project_data['category']}
                    )
                    if category_created:
                        logger.info(f'Создана новая категория: {category.title} (ID: {category_id})')

                    subcategory, subcategory_created = SubCategory.objects.get_or_create(
                        id=subcategory_id, defaults={'title': project_data['subcategory'], 'category': category}
                    )
                    if subcategory_created:
                        logger.info(f'Создана новая подкатегория: {subcategory.title} (ID: {subcategory_id})')

                    if Project.objects.filter(link=project_data['link']).exists():
                        logger.warning(f'Проект уже существует: {project_data["link"]}')
                        continue

                    project = Project.objects.create(
                        title=project_data['title'],
                        link=project_data['link'],
                        description=project_data['description'],
                        category=category,
                        subcategory=subcategory,
                        pub_date=project_data['publish_date'],
                        price=project_data['price'] or 0,
                    )

                    saved_count += 1
                    logger.debug(f'Сохранен проект: {project.title}')

            except Exception as e:
                logger.error(f'Ошибка при сохранении проекта {project_data.get("title", "Без названия")}: {e}')

        logger.info(f'Всего сохранено проектов: {saved_count}')
        return saved_count
