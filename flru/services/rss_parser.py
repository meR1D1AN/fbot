import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import parse_qs, urlparse

import feedparser
from django.utils import timezone

from flru.models import Category, Project

logger = logging.getLogger(__name__)


@dataclass
class CategoryClass:
    category_id: int | None = None
    category_title: str | None = None
    subcategory_id: int | None = None
    subcategory_title: str | None = None
    link: str | None = None


class DynamicParser:
    """Новый динамический класс для парсинга RSS с fl.ru"""

    @staticmethod
    def feed_link(link: str) -> dict:
        return feedparser.parse(link)

    @staticmethod
    def parse_category(link: str) -> CategoryClass:
        """Должен из ссылки получить инфу, и потом её сохранить в БД"""
        feed = DynamicParser.feed_link(link)
        raw_title = feed.get('feed', {}).get('title', '')

        prefix = 'Заказы на FL.ru (Фри-ланс: '
        category_title = subcategory_title = None
        if raw_title.startswith(prefix):
            payload = raw_title[len(prefix) :].rstrip(')')
            parts = [part.strip() for part in payload.split(' - ', 1)]
            category_title = parts[0] if parts else None
            subcategory_title = parts[1] if len(parts) > 1 else None

        query_params = parse_qs(urlparse(link).query)
        category_id = int(query_params.get('category', [0])[0])
        subcategory_id = int(query_params.get('subcategory', [0])[0])

        return CategoryClass(
            category_id=category_id,
            category_title=category_title,
            subcategory_id=subcategory_id,
            subcategory_title=subcategory_title,
        )

    @staticmethod
    def _parse_link(category: Category) -> int:
        try:
            logger.info(
                f'Парсинг проектов для категории: {category.category_title or "без названия"} (ID: {category.id})'
            )
            feed = DynamicParser.feed_link(category.link)
            projects_to_create = []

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

                    link_project = entry.get('link', '')
                    description = entry.get('summary', '')
                    published_parsed = entry.get('published_parsed')
                    publish_date = timezone.make_aware(datetime.fromtimestamp(time.mktime(published_parsed)))
                    projects_to_create.append(
                        Project(
                            pub_date=publish_date,
                            title=title,
                            price=price,
                            link=link_project,
                            description=description,
                            category=category,
                        )
                    )

                except (KeyError, IndexError, ValueError, TypeError) as e:
                    logger.warning(f'Пропущена запись из-за ошибки: {e}')
                    continue

            Project.objects.bulk_create(projects_to_create, ignore_conflicts=True)
            logger.info(
                f'Создано {len(projects_to_create)} проектов для категории {category.category_title or category.id}'
            )
            return len(projects_to_create)

        except Exception as e:
            logger.exception('Ошибка при парсинге категории %s: %s', category.link, e)
            return 0

    @staticmethod
    def parse_all_categories() -> dict[str, int]:
        summary: dict[str, int] = {}
        categories = Category.objects.filter(link__isnull=False).exclude(link='')

        for category in categories:
            added = DynamicParser._parse_link(category)
            key_parts = [category.category_title or 'Без категории']
            if category.subcategory_title:
                key_parts.append(category.subcategory_title)
            title = ' -> '.join(key_parts)
            summary[title] = added

        return summary
