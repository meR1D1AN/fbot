import logging
import re
from urllib.parse import parse_qs, urlparse

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


def clean_fl_url(url: str) -> str:
    """
    Очищает ссылку от редиректа fl.ru, если он есть.
    Пример: https://www.fl.ru/away/?href=https%3A%2F%2Fgoogle.com -> https://google.com
    """
    if '/away/?href=' in url:
        try:
            parsed_url = urlparse(url)
            query_params = parse_qs(parsed_url.query)
            return query_params.get('href', [url])[0]
        except Exception:
            return url
    return url


def get_full_description(url: str) -> str | None:
    """
    Получает полное описание проекта с fl.ru.
    """
    try:
        logger.info(f'Парсим описание проекта: {url=}')
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36',  # noqa
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8,application/json;charset=utf-8',  # noqa
            'Accept-Language': 'ru,en-US;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip,deflate,br,zstd',
            'Origin': 'https://www.fl.ru',
            'Referer': 'https://www.fl.ru/',
            'DNT': '1',
            'Pragma': 'no-cache',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Cache-Control': 'private,no-cache,no-store,must-revalidate,max-age=0',
        }
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        description_block = soup.select_one('.fl-project-content__description-text')

        if not description_block:
            logger.warning(f'Блок описания не найден на странице {url=}')
            return None

        # Обработка ссылок в тексте
        for a in description_block.find_all('a', href=True):
            real_url = clean_fl_url(a['href'])
            a.replace_with(real_url)

        # Теперь берем текст с разделителем, ссылки уже заменены на текст URL и потом очищаем от лишнего
        description_text = description_block.get_text(separator='\n').strip()
        description_text = re.sub(r'\n\s*\n\s*\n+', '\n\n', description_text)

        if description_text:
            logger.info(f'Успешно получено описание длиной {len(description_text)} символов')
            return description_text
        else:
            logger.warning(f'Описание пустое на странице {url=}')
            return None

    except requests.RequestException as e:
        logger.exception(f'Ошибка при запросе страницы {url=}: {e=}')
        return None
    except Exception as e:
        logger.exception(f'Неожиданная ошибка при парсинге {url=}: {e=}')
        return None


def is_description_truncated(description: str) -> bool:
    """
    Проверяет, обрезано ли описание (заканчивается на ...).
    """
    return description and description.strip().endswith('...')
