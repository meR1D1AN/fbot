import logging
from dataclasses import dataclass
from decimal import Decimal

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


@dataclass
class TextModelPrice:
    input_price: Decimal
    cached_input_price: Decimal
    output_price: Decimal


@dataclass
class EmbeddingPrice:
    cost: Decimal


class PriceParserService:
    TEXT_TOKENS_SECTION = 'Text tokens'
    EMBEDDINGS_SECTION = 'Embeddings'
    STANDARD_TABLE_INDEX = 2

    def __init__(self):
        self.link = 'https://developers.openai.com/api/docs/pricing'
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36',  # noqa
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8,application/json;charset=utf-8',  # noqa
            'Accept-Language': 'ru,en-US;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip,deflate',
            'Origin': 'https://developers.openai.com',
            'Referer': 'https://developers.openai.com',
            'DNT': '1',
            'Pragma': 'no-cache',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Cache-Control': 'no-cache',
        }

    def _get_page_content(self) -> BeautifulSoup | None:
        try:
            response = requests.get(self.link, headers=self.headers, timeout=10)
            response.raise_for_status()
            return BeautifulSoup(response.content, 'html.parser')
        except Exception as e:
            logger.exception(f'Ошибка при получении страницы: {e=}')
            return None

    def _parse_price(self, price_str: str) -> Decimal:
        """Вспомогательный метод для очистки и конвертации цены."""
        clean_value = price_str.lstrip('$€£').strip()
        return Decimal(clean_value)

    def get_text_price_by_name(self, model_name: str) -> TextModelPrice | None:
        """
        Ищет стоимость конкретной текстовой модели на сайте
        """
        try:
            soup = self._get_page_content()
            p_tag = soup.find('p', string=self.TEXT_TOKENS_SECTION)
            if not p_tag:
                return None

            try:
                # Нам нужна таблица Standard, поэтому берём 3 по индексу, если измениться - получим None
                table = p_tag.find_all_next('table')[self.STANDARD_TABLE_INDEX]
            except IndexError:
                logger.error("Не найдена таблица Standard после 'Text tokens'")
                return None

            for row in table.find_all('tr')[1:]:
                cols = row.find_all('td')
                if not cols:
                    continue
                current_model = cols[0].get_text(strip=True)

                if current_model.lower() == model_name.lower():
                    input_price = self._parse_price(cols[1].get_text(strip=True))
                    cached_input_price = self._parse_price(cols[2].get_text(strip=True))
                    output_price = self._parse_price(cols[3].get_text(strip=True))
                    return TextModelPrice(
                        input_price=input_price, cached_input_price=cached_input_price, output_price=output_price
                    )

            return None
        except Exception as e:
            logger.exception(f'Ошибка при парсинге цены text tokens: {e=}')
            return None

    def get_embedding_price_by_name(self, model_name: str) -> EmbeddingPrice | None:
        """
        Ищет стоимость конкретной embedding модели на сайте.
        """
        try:
            soup = self._get_page_content()
            p_tag = soup.find('p', string=self.EMBEDDINGS_SECTION)
            if not p_tag:
                return None

            table = p_tag.find_next('table')
            if not table:
                return None

            for row in table.find_all('tr')[1:]:
                cols = row.find_all('td')
                if not cols:
                    continue
                current_model = cols[0].get_text(strip=True)

                if current_model.lower() == model_name.lower():
                    cost = self._parse_price(cols[1].get_text(strip=True))
                    return EmbeddingPrice(cost)

            return None
        except Exception as e:
            logger.exception(f'Ошибка при парсинге цены embedding: {e=}')
            return None
